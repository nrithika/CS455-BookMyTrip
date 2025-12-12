from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from uuid import UUID
from datetime import datetime

from ..schemas import ServiceCreate, ServiceRead, ServiceSearchItem, StopRead, ServiceUpdate, ServiceDetail, ServiceProviderProfileRead
from ..pricing import compute_dynamic_price, compute_segment_price
from ..deps import current_provider, current_customer
from ..db import get_db
from ..crud import create_trip_with_seats, search_trips_with_stops, get_service_provider_by_id
from ..core.notification_service import notify_customers_on_trip_change
from ..models import BookingItem, Booking, Trip
from ..core.realtime import sse_stream


router = APIRouter(prefix="/api/v1/services", tags=["services"])


@router.post("/", response_model=ServiceRead, status_code=201)
def create_service(payload: ServiceCreate, me = Depends(current_provider), db: Session = Depends(get_db)):
    if payload.arrive_at <= payload.depart_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="arrive_at must be after depart_at")
    if payload.seat_rows * payload.seat_cols <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid seat matrix dimensions")
    # Validate occupied seats range
    for seat in payload.occupied_seats:
        if seat.row < 0 or seat.row >= payload.seat_rows or seat.col < 0 or seat.col >= payload.seat_cols:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="occupied seat out of bounds")
    # Validate stops: ensure ordered by sequence, first/last align with origin/destination timing
    if payload.stops:
        try:
            sorted_stops = sorted(payload.stops, key=lambda s: int(s.get("sequence", 0)))
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid stops sequence")
        # Optional: enforce monotonic times when provided
        def _coerce_dt(v):
            if v is None:
                return None
            if isinstance(v, datetime):
                return v.replace(tzinfo=None) if getattr(v, 'tzinfo', None) else v
            if isinstance(v, str):
                try:
                    vv = v.replace('Z', '+00:00')
                    dt = datetime.fromisoformat(vv)
                    return dt.replace(tzinfo=None) if getattr(dt, 'tzinfo', None) else dt
                except Exception:
                    return None
            return None
        last_time = _coerce_dt(payload.depart_at)
        for s in sorted_stops:
            arr = _coerce_dt(s.get("arrive_at"))
            dep = _coerce_dt(s.get("depart_at"))
            if arr and arr < last_time:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="stops times must be non-decreasing")
            if dep and arr and dep < arr:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="stop depart_at before arrive_at")
            last_time = dep or arr or last_time

    trip = create_trip_with_seats(
        db,
        provider_id=me.id,
        mode=payload.mode,
        origin=payload.origin,
        destination=payload.destination,
        depart_at=payload.depart_at,
        arrive_at=payload.arrive_at,
        base_price=payload.base_price,
        seat_rows=payload.seat_rows,
        seat_cols=payload.seat_cols,
        occupied_seats=[s.model_dump() for s in payload.occupied_seats],
        stops=sorted(payload.stops, key=lambda s: int(s.get("sequence", 0))) if payload.stops else [],
    )
    return {
        "id": str(trip.id),
        "provider_id": str(trip.provider_id),
        "mode": trip.mode,
        "origin": trip.origin,
        "destination": trip.destination,
        "depart_at": trip.depart_at,
        "arrive_at": trip.arrive_at,
        "base_price": trip.base_price,
        "dynamic_price": compute_dynamic_price(db, trip),
        "seat_rows": trip.seat_rows,
        "seat_cols": trip.seat_cols,
    }


@router.get("/search", response_model=list[ServiceSearchItem])
def search_services(
    source: str = Query(..., min_length=1),
    destination: str = Query(..., min_length=1),
    travel_date: str = Query(..., description="ISO date (YYYY-MM-DD)"),
    me = Depends(current_customer),
    db: Session = Depends(get_db),
):
    from datetime import datetime

    try:
        date_obj = datetime.fromisoformat(travel_date)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid date format")

    trips = search_trips_with_stops(db, source=source, destination=destination, travel_date=date_obj)

    # Seats owned by this customer for each trip
    # BookingItem -> Booking -> customer_id matches me.id
    results: list[ServiceSearchItem] = []
    for t in trips:
        # owned seats for this trip
        owned = (
            db.query(BookingItem.seat_no)
            .join(Booking, BookingItem.booking_id == Booking.id)
            .filter(Booking.trip_id == t.id, Booking.customer_id == me.id)
            .all()
        )
        owned_list = [row[0] for row in owned]
        # Compute segment indices for requested source -> destination within this trip
        # Build full node list including endpoints
        ordered_stops = sorted(t.stops or [], key=lambda s: s.sequence)
        labels: list[str] = [t.origin] + [s.location for s in ordered_stops] + [t.destination]
        # Case-insensitive exact matching; choose earliest valid pair
        src_candidates = [i for i, name in enumerate(labels) if name.lower() == source.lower()]
        dst_candidates = [i for i, name in enumerate(labels) if name.lower() == destination.lower()]
        seg_from = None
        seg_to = None
        for si in src_candidates:
            for di in dst_candidates:
                if di > si:
                    seg_from = si
                    seg_to = di
                    break
            if seg_from is not None:
                break

        seg_price = None
        try:
            if seg_from is not None and seg_to is not None:
                seg_price = compute_segment_price(db, trip=t, from_index=seg_from, to_index=seg_to)
        except Exception:
            seg_price = None

        # Get provider details
        provider = get_service_provider_by_id(db, t.provider_id)
        provider_data = None
        if provider:
            provider_data = ServiceProviderProfileRead(
                id=provider.id,
                email=provider.email,
                legal_name=provider.legal_name,
                company_name=provider.company_name,
                description=provider.description,
                phone=provider.phone,
                address=provider.address,
                city=provider.city,
                state=provider.state,
                country=provider.country,
                postal_code=provider.postal_code,
                website=provider.website,
                license_id=provider.license_id,
                contact_email=provider.contact_email,
                is_active=provider.is_active,
            )
        
        item = ServiceSearchItem(
            id=str(t.id),
            provider_id=str(t.provider_id),
            mode=t.mode,
            origin=t.origin,
            destination=t.destination,
            depart_at=t.depart_at,
            arrive_at=t.arrive_at,
            base_price=t.base_price,
            dynamic_price=compute_dynamic_price(db, t),
            seat_rows=t.seat_rows,
            seat_cols=t.seat_cols,
            owned_seats=owned_list,
            stops=[StopRead(sequence=s.sequence, location=s.location, arrive_at=s.arrive_at, depart_at=s.depart_at) for s in t.stops],
            segment_from_index=seg_from,
            segment_to_index=seg_to,
            segment_price=seg_price,
            provider=provider_data,
        )
        results.append(item)
    return results


@router.get("/browse", response_model=list[ServiceRead])
def browse_services(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List upcoming active services for quick discovery."""
    from datetime import datetime
    from ..models import ServiceProvider
    now = datetime.utcnow()
    trips = (
        db.query(Trip)
        .join(ServiceProvider, Trip.provider_id == ServiceProvider.id)
        .filter(
            Trip.status == "active",
            Trip.arrive_at >= now,
            ServiceProvider.is_active == True,  # Only show trips from active providers
        )
        .order_by(Trip.depart_at.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": str(t.id),
            "provider_id": str(t.provider_id),
            "mode": t.mode,
            "origin": t.origin,
            "destination": t.destination,
            "depart_at": t.depart_at,
            "arrive_at": t.arrive_at,
            "base_price": t.base_price,
            "dynamic_price": compute_dynamic_price(db, t),
            "seat_rows": t.seat_rows,
            "seat_cols": t.seat_cols,
        }
        for t in trips
    ]


@router.get("/mine", response_model=list[ServiceRead])
def list_my_services(me = Depends(current_provider), db: Session = Depends(get_db)):
    from ..models import Trip
    trips = db.query(Trip).filter(Trip.provider_id == me.id).order_by(Trip.depart_at.desc()).all()
    return [
        {
            "id": str(t.id),
            "provider_id": str(t.provider_id),
            "mode": t.mode,
            "origin": t.origin,
            "destination": t.destination,
            "depart_at": t.depart_at,
            "arrive_at": t.arrive_at,
            "base_price": t.base_price,
            "dynamic_price": compute_dynamic_price(db, t),
            "seat_rows": t.seat_rows,
            "seat_cols": t.seat_cols,
        }
        for t in trips
    ]


@router.get("/metrics")
def provider_metrics(me = Depends(current_provider), db: Session = Depends(get_db)):
    """Aggregated metrics for the logged-in provider."""
    # Active services
    active_services = db.query(Trip).filter(Trip.provider_id == me.id, Trip.status == "active").count()
    # Total bookings across provider's trips
    total_bookings = (
        db.query(Booking)
        .join(Trip, Booking.trip_id == Trip.id)
        .filter(Trip.provider_id == me.id)
        .count()
    )
    # Revenue from completed payments for provider's trips
    from ..models import Payment
    revenue = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .join(Booking, Payment.booking_id == Booking.id)
        .join(Trip, Booking.trip_id == Trip.id)
        .filter(Trip.provider_id == me.id, Payment.state == "completed")
        .scalar()
        or 0
    )
    # Cancelled bookings across provider's trips
    cancelled = (
        db.query(Booking)
        .join(Trip, Booking.trip_id == Trip.id)
        .filter(Trip.provider_id == me.id, Booking.state == "cancelled")
        .count()
    )
    return {
        "active_services": active_services,
        "bookings": total_bookings,
        "revenue": int(revenue),
        "cancelled": cancelled,
    }


@router.patch("/{trip_id:uuid}", response_model=ServiceRead)
def update_service(trip_id: UUID, payload: ServiceUpdate, me = Depends(current_provider), db: Session = Depends(get_db)):
    from ..models import Trip, TripStop
    trip = db.query(Trip).filter(Trip.id == trip_id, Trip.provider_id == me.id).first()
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    # Capture previous times to inform reschedule notification
    prev_depart = trip.depart_at
    prev_arrive = trip.arrive_at
    data = payload.model_dump(exclude_none=True)
    stops_payload = data.pop("stops", None)
    for k, v in data.items():
        setattr(trip, k, v)
    db.add(trip)
    # If stops provided, replace all stops with validation
    if stops_payload is not None:
        # Validate sequence order and monotonic times against trip times
        try:
            sorted_stops = sorted(stops_payload, key=lambda s: int(s.get("sequence", 0)))
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid stops sequence")
        def _coerce_dt(v):
            if v is None:
                return None
            if isinstance(v, datetime):
                return v.replace(tzinfo=None) if getattr(v, 'tzinfo', None) else v
            if isinstance(v, str):
                try:
                    vv = v.replace('Z', '+00:00')
                    dt = datetime.fromisoformat(vv)
                    return dt.replace(tzinfo=None) if getattr(dt, 'tzinfo', None) else dt
                except Exception:
                    return None
            return None
        last_time = _coerce_dt(trip.depart_at)
        for s in sorted_stops:
            arr = _coerce_dt(s.get("arrive_at"))
            dep = _coerce_dt(s.get("depart_at"))
            if arr and last_time and arr < last_time:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="stops times must be non-decreasing")
            if dep and arr and dep < arr:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="stop depart_at before arrive_at")
            last_time = dep or arr or last_time
        # Ensure last_time does not exceed trip.arrive_at when both set
        if trip.arrive_at and last_time and last_time > (trip.arrive_at.replace(tzinfo=None) if getattr(trip.arrive_at, 'tzinfo', None) else trip.arrive_at):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="last stop time exceeds trip arrive_at")
        # Replace stops
        db.query(TripStop).filter(TripStop.trip_id == trip.id).delete()
        for s in sorted_stops:
            db.add(TripStop(
                trip_id=trip.id,
                sequence=int(s.get("sequence", 0)),
                location=str(s.get("location")),
                arrive_at=_coerce_dt(s.get("arrive_at")),
                depart_at=_coerce_dt(s.get("depart_at")),
            ))
    db.add(trip)
    db.commit()
    db.refresh(trip)
    try:
        # If schedule fields changed, notify confirmed customers
        changed = False
        if payload.depart_at is not None and payload.depart_at != prev_depart:
            changed = True
        if payload.arrive_at is not None and payload.arrive_at != prev_arrive:
            changed = True
        if changed:
            notify_customers_on_trip_change(db, trip=trip, change_type="rescheduled", previous_depart_at=prev_depart, previous_arrive_at=prev_arrive)
    except Exception:
        pass
    return trip


@router.delete("/{trip_id:uuid}")
def delete_service(trip_id: UUID, me = Depends(current_provider), db: Session = Depends(get_db)):
    from ..models import Trip
    trip = db.query(Trip).filter(Trip.id == trip_id, Trip.provider_id == me.id).first()
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    try:
        # Notify customers before deletion (treated as cancellation)
        notify_customers_on_trip_change(db, trip=trip, change_type="cancelled")
    except Exception:
        pass
    db.delete(trip)
    db.commit()
    return {"deleted": True}


@router.get("/{trip_id:uuid}", response_model=ServiceDetail)
def get_service(trip_id: UUID, db: Session = Depends(get_db)):
    from ..models import Trip
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    # Collect occupied seats from BookingItems for this trip's confirmed bookings only
    from ..models import Booking, BookingItem
    occupied = (
        db.query(BookingItem.seat_no)
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip.id, Booking.state == "confirmed")
        .all()
    )
    occupied_list = [row[0] for row in occupied]
    
    # Get provider details
    provider = get_service_provider_by_id(db, trip.provider_id)
    provider_data = None
    if provider:
        provider_data = ServiceProviderProfileRead(
            id=provider.id,
            email=provider.email,
            legal_name=provider.legal_name,
            company_name=provider.company_name,
            description=provider.description,
            phone=provider.phone,
            address=provider.address,
            city=provider.city,
            state=provider.state,
            country=provider.country,
            postal_code=provider.postal_code,
            website=provider.website,
            license_id=provider.license_id,
            contact_email=provider.contact_email,
            is_active=provider.is_active,
        )
    
    return {
        "id": str(trip.id),
        "provider_id": str(trip.provider_id),
        "mode": trip.mode,
        "origin": trip.origin,
        "destination": trip.destination,
        "depart_at": trip.depart_at,
        "arrive_at": trip.arrive_at,
        "base_price": trip.base_price,
        "dynamic_price": compute_dynamic_price(db, trip),
        "seat_rows": trip.seat_rows,
        "seat_cols": trip.seat_cols,
        "stops": [
            {"sequence": s.sequence, "location": s.location, "arrive_at": s.arrive_at, "depart_at": s.depart_at}
            for s in trip.stops
        ],
        "occupied_seats": occupied_list,
        "provider": provider_data,
    }


@router.get("/{trip_id:uuid}/segment-availability")
def segment_availability(
    trip_id: UUID,
    from_index: int = Query(..., ge=0),
    to_index: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    """Return seats unavailable for a given segment [from_index, to_index) and the segment price per seat."""
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    if to_index <= from_index:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid segment indices")

    def overlap(a0: int, a1: int, b0: int, b1: int) -> bool:
        return max(a0, b0) < min(a1, b1)

    # Confirmed booking items overlapping the segment
    confirmed = (
        db.query(BookingItem.seat_no, BookingItem.from_index, BookingItem.to_index)
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip.id, Booking.state == "confirmed")
        .all()
    )
    unavailable: set[str] = set()
    for seat_no, fi, ti in confirmed:
        try:
            if overlap(int(from_index), int(to_index), int(fi or 0), int(ti or 0)):
                unavailable.add(seat_no)
        except Exception:
            unavailable.add(seat_no)

    # Active locks overlapping the segment
    from datetime import datetime, timezone
    now = datetime.now(tz=timezone.utc)
    from ..models import SeatLock
    locks = (
        db.query(SeatLock.seat_no, SeatLock.from_index, SeatLock.to_index)
        .filter(SeatLock.trip_id == trip.id, SeatLock.expires_at > now)
        .all()
    )
    for seat_no, fi, ti in locks:
        try:
            if overlap(int(from_index), int(to_index), int(fi or 0), int(ti or 0)):
                unavailable.add(seat_no)
        except Exception:
            unavailable.add(seat_no)

    price = compute_segment_price(db, trip=trip, from_index=from_index, to_index=to_index)
    return {"trip_id": str(trip.id), "unavailable_seats": sorted(unavailable), "segment_price": price}


@router.get("/{trip_id:uuid}/availability/stream")
async def availability_stream(trip_id: UUID, db: Session = Depends(get_db)):
    # Server-Sent Events stream for live availability and dynamic price
    generator = sse_stream(db, trip_id=str(trip_id))
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # for nginx proxies
        },
    )


 

