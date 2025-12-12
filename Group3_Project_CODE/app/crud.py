from typing import Optional

from sqlalchemy.orm import Session
from datetime import datetime
try:
    from rapidfuzz import fuzz, process as fuzz_process
except Exception:
    fuzz = None
    fuzz_process = None

from .models import Customer, ServiceProvider, RegistrationOTP, Trip, Seat, TripStop, Booking, BookingItem, SeatLock, Payment, PassengerProfile, ChatSession, ChatMessage, WaitlistEntry, Review, Notification
from .pricing import compute_dynamic_price, compute_segment_price


# Removed generic user CRUD


# Customer CRUD
def get_customer_by_email(db: Session, email: str) -> Optional[Customer]:
    return db.query(Customer).filter(Customer.email == email).first()


def create_customer(db: Session, *, email: str, hashed_password: str) -> Customer:
    customer = Customer(email=email, hashed_password=hashed_password)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def get_customer_by_id(db: Session, customer_id) -> Optional[Customer]:
    return db.query(Customer).filter(Customer.id == customer_id).first()


def set_customer_active(db: Session, customer_id, *, active: bool) -> Optional[Customer]:
    customer = get_customer_by_id(db, customer_id)
    if not customer:
        return None
    customer.is_active = active
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


# ServiceProvider CRUD
def get_service_provider_by_email(db: Session, email: str) -> Optional[ServiceProvider]:
    return db.query(ServiceProvider).filter(ServiceProvider.email == email).first()


def create_service_provider(db: Session, *, email: str, hashed_password: str) -> ServiceProvider:
    provider = ServiceProvider(email=email, hashed_password=hashed_password)
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def get_service_provider_by_id(db: Session, provider_id) -> Optional[ServiceProvider]:
    return db.query(ServiceProvider).filter(ServiceProvider.id == provider_id).first()


def set_service_provider_active(db: Session, provider_id, *, active: bool) -> Optional[ServiceProvider]:
    provider = get_service_provider_by_id(db, provider_id)
    if not provider:
        return None
    provider.is_active = active
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def update_service_provider_profile(db: Session, provider_id, *, profile_data: dict) -> Optional[ServiceProvider]:
    """Update service provider profile details."""
    provider = get_service_provider_by_id(db, provider_id)
    if not provider:
        return None
    for key, value in profile_data.items():
        if hasattr(provider, key) and value is not None:
            setattr(provider, key, value)
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def _cancel_booking_with_refund_and_notify(
    db: Session,
    booking: Booking,
    trip: Trip,
    reason: str = "Service provider account deleted",
    penalty_amount: int = 0,
) -> tuple[int, bool]:
    """
    Cancel a booking, process refund if applicable, and send email notification to customer.
    
    Args:
        booking: The booking to cancel
        trip: The trip associated with the booking
        reason: Reason for cancellation
        penalty_amount: Penalty amount (0 for provider deletion - full refund)
    
    Returns:
        Tuple of (refund_amount, notification_sent)
    """
    from datetime import datetime, timezone
    from .core.notification_service import notify_customer
    
    # Mark booking as cancelled
    booking.state = "cancelled"
    booking.penalty_amount = penalty_amount
    db.add(booking)
    
    # Process refund if payment was completed
    pay = db.query(Payment).filter(Payment.booking_id == booking.id).first()
    refund_amount = 0
    if pay and pay.state == "completed":
        # Full refund (no penalty for provider deletion)
        refund_amount = max(0, (booking.total_amount or 0) - penalty_amount)
        # Mark payment as refunded
        pay.state = "refunded"
        db.add(pay)
    
    # Get customer to send notification
    customer = db.query(Customer).filter(Customer.id == booking.customer_id).first()
    notification_sent = False
    
    if customer:
        try:
            # Prepare notification details
            title = "Booking Cancelled - Service Provider Account Deleted"
            
            if refund_amount > 0:
                body = (
                    f"Dear Customer,\n\n"
                    f"We regret to inform you that your booking {booking.ref} for the trip from {trip.origin} to {trip.destination} "
                    f"has been cancelled because the service provider has deleted their account.\n\n"
                    f"Booking Details:\n"
                    f"- Booking Reference: {booking.ref}\n"
                    f"- Trip: {trip.mode} from {trip.origin} to {trip.destination}\n"
                    f"- Departure: {trip.depart_at}\n"
                    f"- Arrival: {trip.arrive_at}\n"
                    f"- Total Amount: ₹{booking.total_amount}\n\n"
                    f"Refund Information:\n"
                    f"- Refund Amount: ₹{refund_amount}\n"
                    f"- Penalty: ₹{penalty_amount}\n"
                    f"- Refund will be processed to your original payment method within 5-7 business days.\n\n"
                    f"We apologize for any inconvenience caused. Please contact our support team if you have any questions.\n\n"
                    f"Best regards,\nBookYourTrip Team"
                )
            else:
                body = (
                    f"Dear Customer,\n\n"
                    f"We regret to inform you that your booking {booking.ref} for the trip from {trip.origin} to {trip.destination} "
                    f"has been cancelled because the service provider has deleted their account.\n\n"
                    f"Booking Details:\n"
                    f"- Booking Reference: {booking.ref}\n"
                    f"- Trip: {trip.mode} from {trip.origin} to {trip.destination}\n"
                    f"- Departure: {trip.depart_at}\n"
                    f"- Arrival: {trip.arrive_at}\n"
                    f"- Total Amount: ₹{booking.total_amount}\n\n"
                    f"Refund Information:\n"
                    f"- No payment was completed for this booking, so no refund is applicable.\n\n"
                    f"We apologize for any inconvenience caused. Please contact our support team if you have any questions.\n\n"
                    f"Best regards,\nBookYourTrip Team"
                )
            
            meta = {
                "booking_id": str(booking.id),
                "booking_ref": booking.ref,
                "trip_id": str(trip.id),
                "penalty_amount": penalty_amount,
                "refund_amount": refund_amount,
                "reason": reason,
            }
            
            # Send notification (includes email)
            notify_customer(
                db,
                customer=customer,
                type="booking_cancelled_provider_deleted",
                title=title,
                body=body,
                meta=meta,
                prefer=["email", "inapp"],  # Ensure email is sent
            )
            
            # Send separate refund notification if applicable
            if refund_amount > 0:
                refund_title = "Refund Processed - Booking Cancelled"
                refund_body = (
                    f"Dear Customer,\n\n"
                    f"This is to confirm that a refund of ₹{refund_amount} for your cancelled booking {booking.ref} "
                    f"has been processed and will be credited to your original payment method within 5-7 business days.\n\n"
                    f"Booking Reference: {booking.ref}\n"
                    f"Refund Amount: ₹{refund_amount}\n"
                    f"Original Amount: ₹{booking.total_amount}\n"
                    f"Penalty: ₹{penalty_amount}\n\n"
                    f"If you have any questions about this refund, please contact our support team.\n\n"
                    f"Best regards,\nBookYourTrip Team"
                )
                notify_customer(
                    db,
                    customer=customer,
                    type="refund_processed",
                    title=refund_title,
                    body=refund_body,
                    meta=meta,
                    prefer=["email", "inapp"],
                )
            
            notification_sent = True
        except Exception as e:
            # Log error but don't fail the deletion
            print(f"[ERROR] Failed to send notification for booking {booking.ref}: {e}")
    
    return refund_amount, notification_sent


def delete_service_provider(db: Session, provider_id) -> bool:
    """
    Permanently delete a service provider and all related data.
    
    IMPORTANT: For upcoming bookings, this function:
    1. Cancels all upcoming bookings
    2. Processes full refunds (no penalty)
    3. Sends email notifications to customers
    4. Preserves cancelled bookings in database for customer records
    5. Marks provider as deleted (soft delete) to preserve customer data
    6. Marks trips as cancelled
    
    This ensures customers can see their cancelled bookings in their dashboard
    while the provider account is effectively deleted (cannot login).
    
    Returns True if provider was deleted, False if not found.
    """
    from datetime import datetime, timezone
    
    provider = get_service_provider_by_id(db, provider_id)
    if not provider:
        return False
    
    # Get all trips for this provider
    trips = db.query(Trip).filter(Trip.provider_id == provider_id).all()
    trip_ids = [t.id for t in trips]
    
    if not trip_ids:
        # No trips, just mark provider as deleted (soft delete for consistency)
        # Mark as inactive to prevent login (email stays same to avoid unique constraint issues)
        provider.is_active = False
        # Invalidate password to prevent any login attempts
        provider.hashed_password = "$2b$12$deleted_provider_account_cannot_login"
        db.add(provider)
        db.query(Review).filter(Review.provider_id == provider_id).delete(synchronize_session=False)
        db.query(Notification).filter(Notification.provider_id == provider_id).delete(synchronize_session=False)
        db.commit()
        return True
    
    # Get all bookings for all trips
    all_bookings = db.query(Booking).filter(Booking.trip_id.in_(trip_ids)).all()
    
    # Separate upcoming and past bookings
    now = datetime.now(tz=timezone.utc)
    upcoming_bookings = []
    past_bookings = []
    
    for booking in all_bookings:
        trip = next((t for t in trips if t.id == booking.trip_id), None)
        if not trip:
            past_bookings.append(booking)
            continue
        
        # Check if trip has departed
        dep = trip.depart_at
        if dep.tzinfo is None:
            dep = dep.replace(tzinfo=timezone.utc)
        
        if now < dep and booking.state in ("confirmed", "pending_payment"):
            # Upcoming booking - cancel with refund and notification
            upcoming_bookings.append((booking, trip))
        else:
            # Past booking or already cancelled - keep for records
            past_bookings.append(booking)
    
    # Process upcoming bookings: cancel, refund, and notify
    for booking, trip in upcoming_bookings:
        try:
            # Cancel with full refund (no penalty for provider deletion)
            refund_amount, notified = _cancel_booking_with_refund_and_notify(
                db,
                booking=booking,
                trip=trip,
                reason="Service provider account deleted",
                penalty_amount=0,  # No penalty - full refund
            )
            print(f"[INFO] Cancelled booking {booking.ref}, refund: ₹{refund_amount}, notified: {notified}")
        except Exception as e:
            # Log error but continue with other bookings
            print(f"[ERROR] Failed to cancel booking {booking.ref}: {e}")
            # Still mark as cancelled even if notification failed
            booking.state = "cancelled"
            booking.penalty_amount = 0
            db.add(booking)
            # Process refund if payment exists
            pay = db.query(Payment).filter(Payment.booking_id == booking.id).first()
            if pay and pay.state == "completed":
                pay.state = "refunded"
                db.add(pay)
    
    # Commit cancellation changes (bookings are now cancelled, refunds processed, notifications sent)
    db.commit()
    
    # Mark all trips as cancelled (preserve for customer records)
    # This allows customers to see their cancelled bookings in dashboard
    db.query(Trip).filter(Trip.id.in_(trip_ids)).update({"status": "cancelled"}, synchronize_session=False)
    db.commit()
    
    # Delete waitlist entries for all trips (no longer needed)
    db.query(WaitlistEntry).filter(WaitlistEntry.trip_id.in_(trip_ids)).delete(synchronize_session=False)
    
    # Delete seat locks for all trips (bookings are cancelled, locks no longer needed)
    db.query(SeatLock).filter(SeatLock.trip_id.in_(trip_ids)).delete(synchronize_session=False)
    
    # IMPORTANT: Keep cancelled bookings in database for customer records
    # Only delete booking items for active bookings, keep items for cancelled bookings
    upcoming_booking_ids = [b.id for b, _ in upcoming_bookings]
    past_booking_ids = [b.id for b in past_bookings]
    
    # Delete booking items only for past bookings (cancelled bookings keep items for customer records)
    if past_booking_ids:
        db.query(BookingItem).filter(BookingItem.booking_id.in_(past_booking_ids)).delete(synchronize_session=False)
        # Delete past bookings (they're old, no refunds needed)
        db.query(Booking).filter(Booking.id.in_(past_booking_ids)).delete(synchronize_session=False)
        # Delete payments for past bookings
        db.query(Payment).filter(Payment.booking_id.in_(past_booking_ids)).delete(synchronize_session=False)
    
    # Keep cancelled bookings, their items, and payments for customer records
    # This allows customers to see cancelled bookings in dashboard with refund information
    
    # Delete reviews for this provider
    db.query(Review).filter(Review.provider_id == provider_id).delete(synchronize_session=False)
    
    # Delete notifications for this provider (but keep customer notifications)
    db.query(Notification).filter(Notification.provider_id == provider_id).delete(synchronize_session=False)
    
    # Mark provider as deleted (soft delete) to preserve customer data
    # This prevents provider from logging in while keeping data for customer records
    provider.is_active = False
    # Invalidate password hash to prevent login attempts
    # Note: We keep the email the same to avoid unique constraint violations
    # The is_active=False check in login endpoint will prevent login
    provider.hashed_password = "$2b$12$deleted_provider_account_cannot_login"
    db.add(provider)
    
    db.commit()
    return True


# Trip / Service creation
def create_trip_with_seats(
    db: Session,
    *,
    provider_id,
    mode: str,
    origin: str,
    destination: str,
    depart_at,
    arrive_at,
    base_price: int,
    seat_rows: int,
    seat_cols: int,
    occupied_seats: list[dict],
    stops: list[dict],
) -> Trip:
    capacity = seat_rows * seat_cols
    trip = Trip(
        provider_id=provider_id,
        mode=mode,
        origin=origin,
        destination=destination,
        depart_at=depart_at,
        arrive_at=arrive_at,
        capacity=capacity,
        base_price=base_price,
        status="active",
        seat_rows=seat_rows,
        seat_cols=seat_cols,
    )
    db.add(trip)
    db.flush()  # get trip.id

    occupied_map = {(s["row"], s["col"]): s for s in occupied_seats}
    seats: list[Seat] = []
    for r in range(seat_rows):
        for c in range(seat_cols):
            occupied = False
            seat_no = f"{r+1}{chr(ord('A')+c)}"
            if (r, c) in occupied_map:
                occupied = bool(occupied_map[(r, c)].get("occupied", True))
                seat_no = occupied_map[(r, c)].get("seat_no", seat_no)
            seats.append(Seat(trip_id=trip.id, row_number=r, col_number=c, seat_no=seat_no, is_occupied=occupied))

    db.add_all(seats)

    # Stops
    if stops:
        stop_rows: list[TripStop] = []
        for s in stops:
            stop_rows.append(TripStop(
                trip_id=trip.id,
                sequence=int(s.get("sequence", 0)),
                location=str(s.get("location")),
                arrive_at=s.get("arrive_at"),
                depart_at=s.get("depart_at"),
            ))
        db.add_all(stop_rows)
    db.commit()
    db.refresh(trip)
    return trip


def search_trips_with_stops(db: Session, *, source: str, destination: str, travel_date) -> list[Trip]:
    # trips where source/destination match main origin/destination or any intermediate stops
    # Join stops twice: source stop <= destination stop by sequence
    # Simplify by fetching candidate trips by date window and filtering in python for correctness
    # IMPORTANT: Filter out cancelled trips and trips from inactive providers
    day_start = travel_date.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = travel_date.replace(hour=23, minute=59, second=59, microsecond=999999)
    candidates = (
        db.query(Trip)
        .join(ServiceProvider, Trip.provider_id == ServiceProvider.id)
        .filter(
            Trip.depart_at <= day_end,
            Trip.arrive_at >= day_start,
            Trip.status == "active",  # Only show active trips
            ServiceProvider.is_active == True,  # Only show trips from active providers
        )
        .all()
    )
    result: list[Trip] = []
    src = source.strip()
    dst = destination.strip()
    for t in candidates:
        # build ordered stops including endpoints
        stops = sorted(t.stops, key=lambda s: s.sequence)
        full: list[tuple[str, datetime | None, datetime | None]] = []
        # origin/depart
        full.append((t.origin, None, t.depart_at))
        for s in stops:
            full.append((s.location, s.arrive_at, s.depart_at))
        full.append((t.destination, t.arrive_at, None))
        # candidate index selection; allow fuzzy match on location names if rapidfuzz available
        labels = [loc for (loc, _, __) in full]
        def _match_indices(query: str) -> list[int]:
            if fuzz_process and fuzz:
                # pick all positions with ratio >= 80 against query
                scores = [(i, fuzz.ratio(query.lower(), labels[i].lower())) for i in range(len(labels))]
                max_score = max((sc for _, sc in scores), default=0)
                threshold = max(75, max_score - 5)  # adaptive threshold near best
                return [i for i, sc in scores if sc >= threshold]
            # fallback to case-insensitive exact
            return [i for i, name in enumerate(labels) if name.lower() == query.lower()]
        src_idx = _match_indices(src)
        dst_idx = _match_indices(dst)
        ok = False
        for si in src_idx:
            for di in dst_idx:
                if di > si:
                    # ensure same-day departure from src
                    dep_time = full[si][2] or full[si+1][1]
                    if dep_time and dep_time.date() == travel_date.date():
                        ok = True
                        break
            if ok:
                break
        if ok:
            result.append(t)
    return result


def lock_seats_for_booking(db: Session, *, customer_id, trip: Trip, seats: list[dict], hold_minutes: int = 10, from_index: int | None = None, to_index: int | None = None) -> tuple[Booking, list[SeatLock]]:
    from datetime import datetime, timedelta, timezone
    now = datetime.now(tz=timezone.utc)
    expires = now + timedelta(minutes=hold_minutes)

    seat_set = {s.seat_no for s in trip.seats}
    for seat in seats:
        seat_no = seat.get("seat_no")
        if not seat_no or seat_no not in seat_set:
            raise ValueError(f"Seat not found: {seat_no}")
        # optional passenger_profile_id validation (must belong to customer)
        pid = seat.get("passenger_profile_id")
        if pid is not None:
            prof = db.query(PassengerProfile).filter(PassengerProfile.id == pid, PassengerProfile.customer_id == customer_id).first()
            if not prof:
                raise ValueError("Invalid passenger_profile_id")

    existing_locks = db.query(SeatLock).filter(
        SeatLock.trip_id == trip.id,
        SeatLock.seat_no.in_([s.get("seat_no") for s in seats]),
        SeatLock.expires_at > now,
    ).all()
    if existing_locks:
        # If all locks belong to the same customer and cover the full selection,
        # reuse the existing pending booking instead of failing.
        locked_seats = {l.seat_no for l in existing_locks}
        requested_seats = {s.get("seat_no") for s in seats}
        if all(l.customer_id == customer_id for l in existing_locks) and locked_seats == requested_seats:
            booking = db.query(Booking).filter(Booking.id == existing_locks[0].booking_id).first()
            if booking and booking.state == "pending_payment":
                return booking, existing_locks
        # Check for segment overlap: allow if requested segment does not overlap
        if from_index is not None and to_index is not None:
            def overlap(a0: int, a1: int, b0: int, b1: int) -> bool:
                # segments [a0, a1) and [b0, b1) overlap if max(a0,b0) < min(a1,b1)
                return max(a0, b0) < min(a1, b1)
            conflicting = [l for l in existing_locks if overlap(int(from_index), int(to_index), int(l.from_index), int(l.to_index))]
            if conflicting:
                raise ValueError("One or more seats are temporarily locked for the selected segment")
        else:
            raise ValueError("One or more seats are temporarily locked")

    confirmed_items = (
        db.query(BookingItem)
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip.id, Booking.state == "confirmed", BookingItem.seat_no.in_([s.get("seat_no") for s in seats]))
        .all()
    )
    if confirmed_items:
        if from_index is not None and to_index is not None:
            def overlap(a0: int, a1: int, b0: int, b1: int) -> bool:
                return max(a0, b0) < min(a1, b1)
            conflicts = [it for it in confirmed_items if overlap(int(from_index), int(to_index), int(it.from_index), int(it.to_index))]
            if conflicts:
                raise ValueError("One or more seats already booked for the selected segment")
        else:
            raise ValueError("One or more seats already booked")

    ref = f"BK{int(now.timestamp())}{str(trip.id)[:6]}"
    # Use segment price per seat when segment is provided; else dynamic full-trip price
    if from_index is not None and to_index is not None:
        price_per_seat = compute_segment_price(db, trip=trip, from_index=int(from_index), to_index=int(to_index))
    else:
        price_per_seat = compute_dynamic_price(db, trip)
    total_amount = price_per_seat * len(seats)
    booking = Booking(customer_id=customer_id, trip_id=trip.id, ref=ref, state="pending_payment", total_amount=total_amount)
    db.add(booking)
    db.flush()

    locks: list[SeatLock] = []
    for seat in seats:
        locks.append(SeatLock(
            trip_id=trip.id,
            booking_id=booking.id,
            customer_id=customer_id,
            seat_no=seat.get("seat_no"),
            from_index=int(from_index or 0),
            to_index=int(to_index or 0),
            passenger_name=seat.get("passenger_name", ""),
            passenger_age=seat.get("passenger_age"),
            passenger_gender=seat.get("passenger_gender"),
            passenger_nationality=seat.get("passenger_nationality"),
            passenger_id_doc=seat.get("passenger_id_doc"),
            passenger_profile_id=seat.get("passenger_profile_id"),
            expires_at=expires,
        ))
    db.add_all(locks)
    db.commit()
    db.refresh(booking)
    return booking, locks


def start_payment_for_booking(db: Session, *, booking_id) -> Payment:
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking or booking.state != "pending_payment":
        raise ValueError("Invalid booking state")
    pay = Payment(booking_id=booking.id, amount=booking.total_amount, state="initiated")
    db.add(pay)
    db.commit()
    db.refresh(pay)
    return pay


def set_payment_otp(db: Session, pay: Payment, *, otp_hashed: str, otp_expires_at) -> Payment:
    pay.otp_hashed = otp_hashed
    pay.otp_expires_at = otp_expires_at
    db.add(pay)
    db.commit()
    db.refresh(pay)
    return pay


def complete_payment_with_otp(db: Session, *, payment_id: str) -> Booking:
    from datetime import datetime, timezone
    pay = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pay or not pay.otp_hashed or not pay.otp_expires_at:
        raise ValueError("Payment not ready for OTP")
    if pay.state not in ("initiated", "authorized"):
        raise ValueError("Payment not in valid state")
    pay.state = "completed"
    pay.completed_at = datetime.now(tz=timezone.utc)
    db.add(pay)
    booking = db.query(Booking).filter(Booking.id == pay.booking_id).first()
    if not booking:
        raise ValueError("Booking not found")
    if booking.state == "cancelled":
        raise ValueError("Booking is cancelled; cannot edit passengers")
    booking.state = "confirmed"
    db.add(booking)
    locks = db.query(SeatLock).filter(SeatLock.booking_id == booking.id).all()
    items = []
    per_seat = booking.total_amount // len(locks) if locks else 0
    for l in locks:
        items.append(BookingItem(
            booking_id=booking.id,
            seat_no=l.seat_no,
            from_index=int(l.from_index or 0),
            to_index=int(l.to_index or 0),
            passenger_name=l.passenger_name,
            passenger_id_doc=l.passenger_id_doc,
            passenger_age=l.passenger_age,
            passenger_gender=l.passenger_gender,
            passenger_nationality=l.passenger_nationality,
            passenger_profile_id=l.passenger_profile_id,
            fare_amount=per_seat,
        ))
    db.add_all(items)
    db.query(SeatLock).filter(SeatLock.booking_id == booking.id).delete()
    db.commit()
    db.refresh(booking)
    return booking


# Waitlist CRUD
def is_trip_fully_booked(db: Session, *, trip_id) -> bool:
    from sqlalchemy import func
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        return False
    capacity = int(trip.capacity or (trip.seat_rows * trip.seat_cols) or 0)
    # Count confirmed seats
    confirmed_count = (
        db.query(func.count(BookingItem.id))
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip.id, Booking.state == "confirmed")
        .scalar()
        or 0
    )
    # Active locks count toward temporary full state
    from datetime import datetime, timezone
    now = datetime.now(tz=timezone.utc)
    lock_count = (
        db.query(func.count(SeatLock.id))
        .filter(SeatLock.trip_id == trip.id, SeatLock.expires_at > now)
        .scalar()
        or 0
    )
    return (confirmed_count + lock_count) >= capacity


def join_waitlist(db: Session, *, customer_id, trip_id, desired_seats: int = 1) -> tuple[WaitlistEntry, int]:
    # precondition: customer is logged in enforced by caller
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise ValueError("Trip not found")
    if trip.status not in ("active", "fully_booked"):
        raise ValueError("Trip not open for waitlist")
    if not is_trip_fully_booked(db, trip_id=trip.id):
        raise ValueError("Trip not fully booked")
    # upsert unique by (trip_id, customer_id)
    entry = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.trip_id == trip.id, WaitlistEntry.customer_id == customer_id)
        .first()
    )
    if entry and entry.status == "active":
        # compute current position
        pos = (
            db.query(WaitlistEntry)
            .filter(WaitlistEntry.trip_id == trip.id, WaitlistEntry.status == "active", WaitlistEntry.created_at <= entry.created_at)
            .count()
        )
        return entry, pos
    if entry and entry.status != "active":
        entry.status = "active"
        entry.desired_seats = desired_seats
        db.add(entry)
    else:
        entry = WaitlistEntry(trip_id=trip.id, customer_id=customer_id, desired_seats=desired_seats, status="active")
        db.add(entry)
    db.commit()
    db.refresh(entry)
    pos = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.trip_id == trip.id, WaitlistEntry.status == "active", WaitlistEntry.created_at <= entry.created_at)
        .count()
    )
    return entry, pos


def waitlist_position(db: Session, *, customer_id, trip_id) -> int | None:
    entry = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.trip_id == trip_id, WaitlistEntry.customer_id == customer_id, WaitlistEntry.status == "active")
        .first()
    )
    if not entry:
        return None
    pos = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.trip_id == trip_id, WaitlistEntry.status == "active", WaitlistEntry.created_at <= entry.created_at)
        .count()
    )
    return pos


def list_my_waitlists(db: Session, *, customer_id) -> list[tuple[WaitlistEntry, int]]:
    rows = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.customer_id == customer_id)
        .order_by(WaitlistEntry.created_at.asc())
        .all()
    )
    out: list[tuple[WaitlistEntry, int]] = []
    for e in rows:
        pos = (
            db.query(WaitlistEntry)
            .filter(WaitlistEntry.trip_id == e.trip_id, WaitlistEntry.status == "active", WaitlistEntry.created_at <= e.created_at)
            .count()
        )
        out.append((e, pos))
    return out


def try_promote_waitlist(db: Session, *, trip_id) -> int:
    """Attempt to allocate newly freed seats to waitlisted customers in FIFO order.

    Returns the number of customers promoted (entries updated and notified by caller).
    """
    from datetime import datetime, timezone
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        return 0
    capacity = int(trip.capacity or (trip.seat_rows * trip.seat_cols) or 0)
    # Count confirmed seats
    confirmed_count = (
        db.query(BookingItem)
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip.id, Booking.state == "confirmed")
        .count()
    )
    now = datetime.now(tz=timezone.utc)
    lock_count = db.query(SeatLock).filter(SeatLock.trip_id == trip.id, SeatLock.expires_at > now).count()
    free = max(0, capacity - confirmed_count - lock_count)
    if free <= 0:
        return 0
    # Get active waitlist entries in FIFO
    entries = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.trip_id == trip.id, WaitlistEntry.status == "active")
        .order_by(WaitlistEntry.created_at.asc())
        .all()
    )
    promoted = 0
    for e in entries:
        if free <= 0:
            break
        if e.desired_seats <= free:
            # Mark as promoted; booking creation will be handled by caller when seats are explicitly selected
            e.status = "promoted"
            db.add(e)
            free -= e.desired_seats
            promoted += 1
    if promoted:
        db.commit()
    return promoted


def _get_free_seat_nos(db: Session, *, trip: Trip, limit: int) -> list[str]:
    from datetime import datetime, timezone
    now = datetime.now(tz=timezone.utc)
    # All seat_nos on trip
    all_seats = [s.seat_no for s in trip.seats]
    # Confirmed
    confirmed = set(
        r[0]
        for r in (
            db.query(BookingItem.seat_no)
            .join(Booking, BookingItem.booking_id == Booking.id)
            .filter(Booking.trip_id == trip.id, Booking.state == "confirmed")
            .all()
        )
    )
    # Active locks
    locked = set(
        r[0]
        for r in (
            db.query(SeatLock.seat_no)
            .filter(SeatLock.trip_id == trip.id, SeatLock.expires_at > now)
            .all()
        )
    )
    free = [s for s in all_seats if s not in confirmed and s not in locked]
    return free[:limit]


def allocate_waitlist_and_confirm(db: Session, *, trip_id) -> list[tuple[WaitlistEntry, Booking]]:
    """Create confirmed bookings for waitlisted entries when seats become available.

    Returns list of tuples of (waitlist_entry, booking) for customers who were allocated.
    """
    from datetime import datetime, timezone
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        return []
    # Active entries in FIFO
    entries = (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.trip_id == trip.id, WaitlistEntry.status == "active")
        .order_by(WaitlistEntry.created_at.asc())
        .all()
    )
    allocated: list[tuple[WaitlistEntry, Booking]] = []
    for e in entries:
        free_needed = e.desired_seats
        free_seats = _get_free_seat_nos(db, trip=trip, limit=free_needed)
        if len(free_seats) < free_needed:
            break
        # Create confirmed booking
        now = datetime.now(tz=timezone.utc)
        ref = f"BK{int(now.timestamp())}{str(trip.id)[:6]}W"
        price_per_seat = compute_dynamic_price(db, trip)
        total_amount = price_per_seat * free_needed
        booking = Booking(customer_id=e.customer_id, trip_id=trip.id, ref=ref, state="confirmed", total_amount=total_amount)
        db.add(booking)
        db.flush()
        items: list[BookingItem] = []
        per_seat = total_amount // free_needed if free_needed else 0
        for seat_no in free_seats:
            items.append(BookingItem(
                booking_id=booking.id,
                seat_no=seat_no,
                passenger_name="Waitlist Passenger",
                passenger_id_doc=None,
                passenger_age=None,
                passenger_gender=None,
                passenger_nationality=None,
                passenger_profile_id=None,
                fare_amount=per_seat,
            ))
        db.add_all(items)
        # Mark entry fulfilled
        e.status = "promoted"
        e.booking_id = booking.id
        db.add(e)
        db.commit()
        db.refresh(booking)
        allocated.append((e, booking))
    return allocated

def upsert_passenger_profile(db: Session, *, customer_id, name: str, age=None, gender=None, nationality=None, id_doc=None) -> PassengerProfile:
    # try to find existing by unique combination
    prof = (
        db.query(PassengerProfile)
        .filter(PassengerProfile.customer_id == customer_id, PassengerProfile.name == name, PassengerProfile.id_doc == id_doc)
        .first()
    )
    if prof:
        # update basic fields
        prof.age = age
        prof.gender = gender
        prof.nationality = nationality
        db.add(prof)
        db.commit()
        db.refresh(prof)
        return prof
    prof = PassengerProfile(customer_id=customer_id, name=name, age=age, gender=gender, nationality=nationality, id_doc=id_doc)
    db.add(prof)
    db.commit()
    db.refresh(prof)
    return prof


def list_passenger_profiles(db: Session, *, customer_id) -> list[PassengerProfile]:
    return db.query(PassengerProfile).filter(PassengerProfile.customer_id == customer_id).order_by(PassengerProfile.name.asc()).all()


# Booking passenger updates
def update_booking_passengers(
    db: Session,
    *,
    booking_id: str,
    customer_id,
    items: list[dict],
) -> Booking:
    """
    Update passenger details for a customer's booking.

    Business rules:
    - Booking must belong to the customer.
    - Booking must be in a modifiable state (pending_payment or confirmed and trip not departed yet).
    - Only fields for provided seat_nos are updated; other seats remain unchanged.
    - When passenger_profile_id is provided, it must belong to the same customer; name/age/... are populated from the profile
      unless overrides are supplied.
    """
    # Validate booking ownership
    booking = db.query(Booking).filter(Booking.id == booking_id, Booking.customer_id == customer_id).first()
    if not booking:
        raise ValueError("Booking not found")

    # Validate trip timing if necessary
    trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
    if not trip:
        raise ValueError("Trip not found for booking")

    # disallow updates after departure
    try:
        from datetime import datetime, timezone
        dep_time = trip.depart_at
        if dep_time.tzinfo is None:
            dep_time = dep_time.replace(tzinfo=timezone.utc)
        if datetime.now(tz=timezone.utc) >= dep_time:
            raise ValueError("Trip already departed; cannot edit passengers")
    except Exception:
        # conservative: disallow when in doubt
        raise ValueError("Invalid trip schedule; cannot edit passengers")

    # Map existing items by seat_no
    booking_items = db.query(BookingItem).filter(BookingItem.booking_id == booking.id).all()
    items_by_seat = {i.seat_no: i for i in booking_items}
    target_seats = {it.get("seat_no") for it in items}
    if not target_seats:
        raise ValueError("No passenger updates provided")

    # Ensure provided seat_nos exist in booking
    missing = [s for s in target_seats if s not in items_by_seat]
    if missing:
        raise ValueError(f"Invalid seat numbers for this booking: {', '.join(sorted(missing))}")

    # Validate any passenger_profile_id and fetch profile
    profile_cache: dict[int, PassengerProfile] = {}
    for it in items:
        pid = it.get("passenger_profile_id")
        if pid is not None:
            prof = profile_cache.get(pid)
            if not prof:
                prof = (
                    db.query(PassengerProfile)
                    .filter(PassengerProfile.id == pid, PassengerProfile.customer_id == customer_id)
                    .first()
                )
                if not prof:
                    raise ValueError("Invalid passenger_profile_id")
                profile_cache[pid] = prof

    # Apply updates
    for it in items:
        seat_no = it.get("seat_no")
        row = items_by_seat[seat_no]
        pid = it.get("passenger_profile_id")
        name = it.get("passenger_name")
        age = it.get("passenger_age")
        gender = it.get("passenger_gender")
        nationality = it.get("passenger_nationality")
        id_doc = it.get("passenger_id_doc")

        if pid is not None:
            prof = profile_cache[pid]
            row.passenger_profile_id = prof.id
            # If name is not supplied, take from profile
            row.passenger_name = name if (name is not None and str(name).strip()) else prof.name
            row.passenger_age = age if age is not None else prof.age
            row.passenger_gender = gender if gender is not None else prof.gender
            row.passenger_nationality = nationality if nationality is not None else prof.nationality
            row.passenger_id_doc = id_doc if id_doc is not None else prof.id_doc
        else:
            # Custom inline passenger
            if not name or not str(name).strip():
                raise ValueError("passenger_name is required when passenger_profile_id is not provided")
            row.passenger_profile_id = None
            row.passenger_name = str(name).strip()
            row.passenger_age = age
            row.passenger_gender = gender
            row.passenger_nationality = nationality
            row.passenger_id_doc = id_doc

        db.add(row)

    db.commit()
    db.refresh(booking)
    return booking

# Registration OTP CRUD
def create_registration_otp(db: Session, *, email: str, actor: str, hashed_otp: str, expires_at) -> RegistrationOTP:
    otp = RegistrationOTP(email=email, actor=actor, hashed_otp=hashed_otp, expires_at=expires_at)
    db.add(otp)
    db.commit()
    db.refresh(otp)
    return otp


def get_latest_registration_otp(db: Session, *, email: str, actor: str) -> RegistrationOTP | None:
    return (
        db.query(RegistrationOTP)
        .filter(RegistrationOTP.email == email, RegistrationOTP.actor == actor, RegistrationOTP.consumed == False)
        .order_by(RegistrationOTP.id.desc())
        .first()
    )


def mark_registration_otp_consumed(db: Session, otp: RegistrationOTP) -> None:
    otp.consumed = True
    db.add(otp)
    db.commit()


def set_registration_token(db: Session, otp: RegistrationOTP, *, token_hashed, token_expires_at) -> RegistrationOTP:
    otp.verified = True
    otp.registration_token_hashed = token_hashed
    otp.registration_token_expires_at = token_expires_at
    db.add(otp)
    db.commit()
    db.refresh(otp)
    return otp


# Chat CRUD
def list_chat_sessions(db: Session, *, customer_id, limit: int = 50) -> list[ChatSession]:
    q = (
        db.query(ChatSession)
        .filter(ChatSession.customer_id == customer_id)
        .order_by(ChatSession.last_message_at.desc().nullslast(), ChatSession.created_at.desc())
        .limit(limit)
    )
    return q.all()


def get_chat_session(db: Session, *, session_id, customer_id) -> ChatSession | None:
    return (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.customer_id == customer_id)
        .first()
    )


def create_chat_session(db: Session, *, customer_id, title: str | None = None) -> ChatSession:
    sess = ChatSession(customer_id=customer_id, title=title)
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess


def add_chat_message(
    db: Session,
    *,
    session: ChatSession,
    customer_id,
    role: str,
    content: str,
    citations: list[str] | None = None,
) -> ChatMessage:
    from datetime import datetime, timezone
    msg = ChatMessage(session_id=session.id, customer_id=customer_id, role=role, content=content, citations=citations or None)
    session.last_message_at = datetime.now(tz=timezone.utc)
    db.add(msg)
    db.add(session)
    db.commit()
    db.refresh(msg)
    return msg


def list_chat_messages(db: Session, *, session_id, customer_id, limit: int = 50) -> list[ChatMessage]:
    # Ensure ownership
    _ = get_chat_session(db, session_id=session_id, customer_id=customer_id)
    if _ is None:
        return []
    return (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id, ChatMessage.customer_id == customer_id)
        .order_by(ChatMessage.created_at.asc())
        .limit(limit)
        .all()
    )


def change_booking(
    db: Session,
    *,
    old_booking_id,
    customer_id,
    new_trip_id,
    seats: list[dict],
    from_index: int,
    to_index: int,
) -> tuple[Booking, Booking, list[SeatLock], int, int]:
    """
    Change an existing booking to a new trip.
    
    Returns:
        (old_booking, new_booking, locks, penalty_amount, refund_amount)
    
    Business rules:
    - Old booking must be confirmed and belong to customer
    - Old booking's trip must not have departed
    - New trip must be active and not departed
    - Seats must be available in new trip
    - Penalty: 10% if change is within 24h of old trip departure, else 0%
    - Refund = old_booking.total_amount - penalty_amount
    - New booking is created in pending_payment state
    - Old booking is marked as "rescheduled"
    """
    from datetime import datetime, timezone, timedelta
    
    # Validate old booking
    old_booking = db.query(Booking).filter(Booking.id == old_booking_id, Booking.customer_id == customer_id).first()
    if not old_booking:
        raise ValueError("Old booking not found")
    
    if old_booking.state != "confirmed":
        raise ValueError(f"Booking must be confirmed to change. Current state: {old_booking.state}")
    
    # Validate old trip hasn't departed
    old_trip = db.query(Trip).filter(Trip.id == old_booking.trip_id).first()
    if not old_trip:
        raise ValueError("Old trip not found")
    
    old_dep = old_trip.depart_at
    if old_dep.tzinfo is None:
        old_dep = old_dep.replace(tzinfo=timezone.utc)
    if datetime.now(tz=timezone.utc) >= old_dep:
        raise ValueError("Cannot change booking after old trip has departed")
    
    # Validate new trip
    new_trip = db.query(Trip).filter(Trip.id == new_trip_id).first()
    if not new_trip:
        raise ValueError("New trip not found")
    
    if new_trip.status != "active":
        raise ValueError("New trip is not active")
    
    new_dep = new_trip.depart_at
    if new_dep.tzinfo is None:
        new_dep = new_dep.replace(tzinfo=timezone.utc)
    if datetime.now(tz=timezone.utc) >= new_dep:
        raise ValueError("New trip has already departed")
    
    # Calculate penalty (10% if within 24h, else 0%)
    hours_to_old_departure = (old_dep - datetime.now(tz=timezone.utc)).total_seconds() / 3600.0
    is_last_minute = hours_to_old_departure <= 24.0
    penalty_rate = 0.1 if is_last_minute else 0.0
    penalty_amount = int(old_booking.total_amount * penalty_rate)
    
    # Lock seats in new trip (reuse existing function)
    new_booking, locks = lock_seats_for_booking(
        db,
        customer_id=customer_id,
        trip=new_trip,
        seats=seats,
        hold_minutes=10,
        from_index=from_index,
        to_index=to_index,
    )
    
    # Calculate refund from old booking (old_amount - penalty)
    # Only refund if payment was completed
    old_payment = db.query(Payment).filter(
        Payment.booking_id == old_booking.id,
        Payment.state == "completed"
    ).first()
    
    refund_amount = 0
    if old_payment:
        refund_amount = max(0, old_booking.total_amount - penalty_amount)
        # Mark old payment as refunded
        old_payment.state = "refunded"
        db.add(old_payment)
    
    # Cancel old booking and release seats
    old_booking.state = "cancelled"
    old_booking.penalty_amount = penalty_amount
    db.add(old_booking)
    
    # Release old booking's seats by removing confirmed booking items
    old_items = db.query(BookingItem).filter(BookingItem.booking_id == old_booking.id).all()
    for item in old_items:
        db.delete(item)
    
    # Don't commit here - let the router handle confirmation logic
    db.flush()
    db.refresh(old_booking)
    db.refresh(new_booking)
    
    return old_booking, new_booking, locks, penalty_amount, refund_amount

