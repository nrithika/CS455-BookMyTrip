from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..deps import current_customer
from ..db import get_db
from ..schemas import (
    BookingInitiateRequest,
    BookingInitiateResponse,
    PaymentStartResponse,
    PaymentVerifyRequest,
    PassengerProfileCreate,
    PassengerProfileRead,
    DashboardBooking,
    DashboardPassengerItem,
    PaymentStartRequest,
    BookingPassengerUpdateRequest,
    BookingChangeRequest,
    BookingChangeResponse,
    WaitlistJoinRequest,
    WaitlistJoinResponse,
    WaitlistPositionResponse,
    WaitlistEntryRead,
)
from ..crud import (
    lock_seats_for_booking,
    start_payment_for_booking,
    set_payment_otp,
    complete_payment_with_otp,
    upsert_passenger_profile,
    list_passenger_profiles,
    update_booking_passengers,
    change_booking,
    join_waitlist,
    waitlist_position,
    list_my_waitlists,
    try_promote_waitlist,
)
from ..models import Trip, Booking, BookingItem, Payment, SeatLock, WaitlistEntry
from ..otp import generate_numeric_otp, hash_value, expiry_timestamp
from ..core.email_service import send_email
from ..core.ai_service import ai_fraud_assess
from ..core.notification_service import notify_customer
from ..core.realtime import publish_trip_availability
from .ai import record_fraud_notification


router = APIRouter(prefix="/api/v1/bookings", tags=["bookings"])


@router.post("/initiate", response_model=BookingInitiateResponse)
def initiate_booking(payload: BookingInitiateRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    from datetime import datetime, timezone
    trip = db.query(Trip).filter(Trip.id == payload.trip_id).first()
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    if trip.status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Trip not bookable")
    # Must be in the future
    try:
        dep_time = trip.depart_at
        if dep_time.tzinfo is None:
            dep_time = dep_time.replace(tzinfo=timezone.utc)
        if dep_time <= datetime.now(tz=timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Trip already departed")
    except Exception:
        # If any parsing issue, be safe and disallow
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip schedule")
    if not payload.seats:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No seats selected")
    # Optionally upsert passenger profiles when not provided
    seats_final = []
    for s in payload.seats:
        seat = dict(s)
        if seat.get("passenger_profile_id") is None and seat.get("passenger_name"):
            prof = upsert_passenger_profile(
                db,
                customer_id=me.id,
                name=seat.get("passenger_name"),
                age=seat.get("passenger_age"),
                gender=seat.get("passenger_gender"),
                nationality=seat.get("passenger_nationality"),
                id_doc=seat.get("passenger_id_doc"),
            )
            seat["passenger_profile_id"] = prof.id
        seats_final.append(seat)

    # Validate segment indices
    if payload.from_index is None or payload.to_index is None or payload.to_index <= payload.from_index:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid segment selection")

    try:
        booking, locks = lock_seats_for_booking(
            db,
            customer_id=me.id,
            trip=trip,
            seats=seats_final,
            hold_minutes=10,
            from_index=payload.from_index,
            to_index=payload.to_index,
        )
        # Publish availability update to reflect new temporary locks
        try:
            publish_trip_availability(db, trip_id=str(trip.id))
        except Exception:
            pass
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return {
        "booking_id": str(booking.id),
        "ref": booking.ref,
        "amount": booking.total_amount,
        "pay_expires_at": max(l.expires_at for l in locks),
        "seats_locked": [
            {
                "seat_no": l.seat_no,
                "passenger_name": l.passenger_name,
                "passenger_age": l.passenger_age,
                "passenger_gender": l.passenger_gender,
                "passenger_nationality": l.passenger_nationality,
                "passenger_id_doc": l.passenger_id_doc,
            }
            for l in locks
        ],
    }


@router.get("/passengers", response_model=list[PassengerProfileRead])
def get_passenger_profiles(me = Depends(current_customer), db: Session = Depends(get_db)):
    return list_passenger_profiles(db, customer_id=me.id)


@router.post("/passengers", response_model=PassengerProfileRead)
def create_or_update_passenger(profile: PassengerProfileCreate, me = Depends(current_customer), db: Session = Depends(get_db)):
    prof = upsert_passenger_profile(db, customer_id=me.id, name=profile.name, age=profile.age, gender=profile.gender, nationality=profile.nationality, id_doc=profile.id_doc)
    return prof


@router.post("/payment/start", response_model=PaymentStartResponse)
def payment_start(payload: PaymentStartRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    try:
        pay = start_payment_for_booking(db, booking_id=payload.booking_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    otp_plain = generate_numeric_otp()
    otp_hashed = hash_value(otp_plain)
    otp_exp = expiry_timestamp(10)
    set_payment_otp(db, pay, otp_hashed=otp_hashed, otp_expires_at=otp_exp)
    send_email("Your payment OTP", me.email, f"OTP: {otp_plain}. Expires in 10 minutes.")

    # AI fraud assessment & provider notification (non-blocking best-effort)
    try:
        booking = db.query(Booking).filter(Booking.id == payload.booking_id).first()
        if booking:
            trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
            locks = db.query(SeatLock).filter(SeatLock.booking_id == booking.id).all()
            many_seats = len(locks) >= 4
            # Last-minute if depart within 24h
            from datetime import datetime, timezone, timedelta
            dep = trip.depart_at if trip else None
            last_minute = False
            if dep:
                dep2 = dep if dep.tzinfo else dep.replace(tzinfo=timezone.utc)
                last_minute = (dep2 - datetime.now(tz=timezone.utc)) <= timedelta(hours=24)
            high_amount = (booking.total_amount or 0) >= 20000
            email_domain_suspicious = me.email.split("@")[-1].lower() in {"mailinator.com", "tempmail.com", "example.com"}
            assessment = ai_fraud_assess({
                "many_seats": many_seats,
                "last_minute": last_minute,
                "high_amount": high_amount,
                "email_domain_suspicious": email_domain_suspicious,
                "mode": trip.mode if trip else None,
                "amount": booking.total_amount,
            })
            if assessment.get("severity") in ("medium", "high") and trip:
                record_fraud_notification(db, trip.provider_id, booking_ref=booking.ref, assessment=assessment)
    except Exception:
        # Do not block payment due to AI side-effects
        pass
    return {"payment_id": str(pay.id), "amount": pay.amount, "otp_sent": True}


@router.post("/payment/verify")
def payment_verify(payload: PaymentVerifyRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    from ..models import Payment
    from ..otp import verify_value
    from datetime import datetime, timezone

    pay = db.query(Payment).filter(Payment.id == payload.payment_id).first()
    if not pay or not pay.otp_hashed or not pay.otp_expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payment id")
    if pay.otp_expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP expired")
    if not verify_value(payload.otp, pay.otp_hashed):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OTP")
    try:
        booking = complete_payment_with_otp(db, payment_id=str(pay.id))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Notify customer of booking confirmation
    try:
        trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
        title = "Booking confirmed"
        body = (
            f"Your booking {booking.ref} for {trip.mode} from {trip.origin} to {trip.destination} "
            f"departing {trip.depart_at} is confirmed."
        ) if trip else f"Your booking {booking.ref} is confirmed."
        meta = {"booking_id": str(booking.id), "booking_ref": booking.ref, "trip_id": str(trip.id) if trip else None}
        notify_customer(db, customer=me, type="booking_confirmed", title=title, body=body, meta=meta)
    except Exception:
        # Non-blocking
        pass

    # Publish availability update to reflect confirmed seats
    try:
        publish_trip_availability(db, trip_id=str(booking.trip_id))
    except Exception:
        pass

    return {"booking_id": str(booking.id), "state": booking.state}


@router.post("/{booking_id:uuid}/cancel")
def cancel_booking(booking_id: UUID, me = Depends(current_customer), db: Session = Depends(get_db)):
    from datetime import datetime, timezone
    booking = db.query(Booking).filter(Booking.id == booking_id, Booking.customer_id == me.id).first()
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    if booking.state == "cancelled":
        # Also include payment/refund snapshot if already processed
        pay = db.query(Payment).filter(Payment.booking_id == booking.id).first()
        refund_amount = max(0, (booking.total_amount or 0) - (booking.penalty_amount or 0)) if pay and (pay.state in ("completed", "refunded")) else 0
        return {
            "booking_id": str(booking.id),
            "state": booking.state,
            "penalty_amount": booking.penalty_amount,
            "payment_state": pay.state if pay else None,
            "refund_amount": refund_amount if pay else 0,
        }
    # Prevent cancellation after departure
    trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
    if not trip:
        raise HTTPException(status_code=400, detail="Trip not found")
    dep = trip.depart_at
    dep2 = dep if dep.tzinfo else dep.replace(tzinfo=timezone.utc)
    if datetime.now(tz=timezone.utc) >= dep2:
        raise HTTPException(status_code=400, detail="Trip already departed; cannot cancel")
    # Simple policy: no penalty if >24h before departure, else 10%
    from datetime import timedelta
    soon = (dep2 - datetime.now(tz=timezone.utc)) <= timedelta(hours=24)
    penalty = int(booking.total_amount * (0.1 if soon else 0.0))
    booking.state = "cancelled"
    booking.penalty_amount = penalty
    db.add(booking)
    # Process refund if payment was completed
    pay = db.query(Payment).filter(Payment.booking_id == booking.id).first()
    refund_amount = 0
    if pay and pay.state == "completed":
        refund_amount = max(0, (booking.total_amount or 0) - penalty)
        # Simulate refund by marking payment as refunded (even if zero amount)
        pay.state = "refunded"
        db.add(pay)
    db.commit()
    db.refresh(booking)

    # Notify customer
    try:
        title = "Booking cancelled"
        if refund_amount > 0:
            body = (
                f"Your booking {booking.ref} has been cancelled. Penalty: {penalty}. "
                f"Refund of ₹{refund_amount} has been processed to your original payment method."
            )
        else:
            body = (
                f"Your booking {booking.ref} has been cancelled. Penalty: {penalty}. "
                "No refund is due as per policy."
            )
        meta = {
            "booking_id": str(booking.id),
            "booking_ref": booking.ref,
            "penalty_amount": penalty,
            "refund_amount": refund_amount,
        }
        notify_customer(db, customer=me, type="booking_cancelled", title=title, body=body, meta=meta)
        # Separate refund notification for audit trail
        if pay:
            r_title = "Refund processed" if refund_amount > 0 else "No refund due"
            r_body = (
                f"Refund status for booking {booking.ref}: ₹{refund_amount} returned."
                if refund_amount > 0
                else f"No refund applicable for booking {booking.ref}."
            )
            notify_customer(db, customer=me, type="refund_processed", title=r_title, body=r_body, meta=meta)
    except Exception:
        pass

    # Publish availability update to reflect released seats
    try:
        publish_trip_availability(db, trip_id=str(booking.trip_id))
    except Exception:
        pass

    # Try auto-allocating and confirming bookings for waitlisted customers
    try:
        from ..crud import allocate_waitlist_and_confirm
        allocated = allocate_waitlist_and_confirm(db, trip_id=booking.trip_id)
        if allocated:
            from ..models import Customer as CustomerModel
            for entry, b in allocated:
                cust = db.query(CustomerModel).filter(CustomerModel.id == entry.customer_id).first()
                if cust:
                    try:
                        notify_customer(
                            db,
                            customer=cust,
                            type="booking_confirmed",
                            title="Booking confirmed from waitlist",
                            body=f"We confirmed your booking {b.ref} from the waitlist.",
                            meta={"booking_id": str(b.id), "booking_ref": b.ref, "trip_id": str(b.trip_id), "waitlist_entry_id": entry.id},
                        )
                    except Exception:
                        pass
    except Exception:
        pass

    return {
        "booking_id": str(booking.id),
        "state": booking.state,
        "penalty_amount": booking.penalty_amount,
        "payment_state": pay.state if pay else None,
        "refund_amount": refund_amount,
    }


@router.post("/{booking_id:uuid}/change", response_model=BookingChangeResponse)
def change_booking_trip(booking_id: UUID, payload: BookingChangeRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    """
    Change an existing confirmed booking to a different trip/service.
    
    This endpoint allows users to:
    - Change their booking to a different trip
    - Select new seats in the new trip
    - Pay the difference (or receive refund if new trip is cheaper)
    - Penalty applies for last-minute changes (within 24h of old trip departure)
    """
    from datetime import datetime, timezone, timedelta
    
    # Validate new trip exists and is bookable
    new_trip = db.query(Trip).filter(Trip.id == payload.new_trip_id).first()
    if not new_trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="New trip not found")
    if new_trip.status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New trip is not active")
    
    # Validate new trip hasn't departed
    try:
        new_dep_time = new_trip.depart_at
        if new_dep_time.tzinfo is None:
            new_dep_time = new_dep_time.replace(tzinfo=timezone.utc)
        if new_dep_time <= datetime.now(tz=timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New trip has already departed")
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid new trip schedule")
    
    if not payload.seats:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No seats selected")
    
    # Validate segment indices
    if payload.from_index is None or payload.to_index is None or payload.to_index <= payload.from_index:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid segment selection")
    
    # Optionally upsert passenger profiles when not provided
    seats_final = []
    for s in payload.seats:
        seat = dict(s)
        if seat.get("passenger_profile_id") is None and seat.get("passenger_name"):
            prof = upsert_passenger_profile(
                db,
                customer_id=me.id,
                name=seat.get("passenger_name"),
                age=seat.get("passenger_age"),
                gender=seat.get("passenger_gender"),
                nationality=seat.get("passenger_nationality"),
                id_doc=seat.get("passenger_id_doc"),
            )
            seat["passenger_profile_id"] = prof.id
        seats_final.append(seat)
    
    # Perform the booking change
    try:
        old_booking, new_booking, locks, penalty_amount, refund_amount = change_booking(
            db,
            old_booking_id=booking_id,
            customer_id=me.id,
            new_trip_id=payload.new_trip_id,
            seats=seats_final,
            from_index=payload.from_index,
            to_index=payload.to_index,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    # Calculate amount due (new booking amount - refund from old booking)
    # If refund_amount > new_amount, user gets money back (negative amount_due)
    # If new_amount > refund_amount, user owes money (positive amount_due)
    amount_due = new_booking.total_amount - refund_amount
    
    # If amount_due <= 0, we can auto-confirm the new booking
    # Otherwise, user needs to pay the difference
    if amount_due <= 0:
        # Auto-confirm: refund covers the new booking cost
        new_booking.state = "confirmed"
        db.add(new_booking)
        
        # Create payment record to track that booking was paid using refund
        auto_payment = Payment(
            booking_id=new_booking.id,
            amount=new_booking.total_amount,
            state="completed"
        )
        db.add(auto_payment)
        
        # Convert locks to booking items
        for lock in locks:
            item = BookingItem(
                booking_id=new_booking.id,
                trip_id=new_booking.trip_id,
                seat_no=lock.seat_no,
                from_index=lock.from_index,
                to_index=lock.to_index,
                passenger_name=lock.passenger_name,
                passenger_age=lock.passenger_age,
                passenger_gender=lock.passenger_gender,
                passenger_nationality=lock.passenger_nationality,
                passenger_id_doc=lock.passenger_id_doc,
                passenger_profile_id=lock.passenger_profile_id,
                fare_amount=new_booking.total_amount // len(locks) if locks else 0,
            )
            db.add(item)
            # Remove the lock since booking is confirmed
            db.delete(lock)
        
        db.commit()
        db.refresh(new_booking)
        
        # Send confirmation notification for auto-confirmed booking
        try:
            new_trip_info = db.query(Trip).filter(Trip.id == new_booking.trip_id).first()
            title = "Booking confirmed"
            body = (
                f"Your booking change is complete. New booking {new_booking.ref} for "
                f"{new_trip_info.mode if new_trip_info else 'N/A'} from {new_trip_info.origin if new_trip_info else 'N/A'} to "
                f"{new_trip_info.destination if new_trip_info else 'N/A'} departing {new_trip_info.depart_at if new_trip_info else 'N/A'} is confirmed."
            )
            meta = {
                "booking_id": str(new_booking.id),
                "booking_ref": new_booking.ref,
                "trip_id": str(new_booking.trip_id),
            }
            notify_customer(db, customer=me, type="booking_confirmed", title=title, body=body, meta=meta)
        except Exception:
            pass
        
        # Get booking items for response
        items = db.query(BookingItem).filter(BookingItem.booking_id == new_booking.id).all()
        seats_info = [
            {
                "seat_no": item.seat_no,
                "passenger_name": item.passenger_name,
                "passenger_age": item.passenger_age,
                "passenger_gender": item.passenger_gender,
                "passenger_nationality": item.passenger_nationality,
                "passenger_id_doc": item.passenger_id_doc,
            }
            for item in items
        ]
        # Use a future expiry for pay_expires_at since booking is already confirmed
        pay_expires_at = datetime.now(tz=timezone.utc) + timedelta(days=1)
    else:
        # User needs to pay the difference - commit the changes (old booking cancelled, new booking created)
        db.commit()
        db.refresh(new_booking)
        db.refresh(old_booking)
        
        # User needs to pay the difference
        seats_info = [
            {
                "seat_no": l.seat_no,
                "passenger_name": l.passenger_name,
                "passenger_age": l.passenger_age,
                "passenger_gender": l.passenger_gender,
                "passenger_nationality": l.passenger_nationality,
                "passenger_id_doc": l.passenger_id_doc,
            }
            for l in locks
        ]
        pay_expires_at = max(l.expires_at for l in locks) if locks else datetime.now(tz=timezone.utc)
    
    # Publish availability updates for both trips
    try:
        publish_trip_availability(db, trip_id=str(old_booking.trip_id))
        publish_trip_availability(db, trip_id=str(new_booking.trip_id))
    except Exception:
        pass
    
    # Notify customer about the booking change
    try:
        old_trip = db.query(Trip).filter(Trip.id == old_booking.trip_id).first()
        title = "Booking changed"
        body = (
            f"Your booking {old_booking.ref} has been changed to a new trip. "
            f"Old trip: {old_trip.mode if old_trip else 'N/A'} from {old_trip.origin if old_trip else 'N/A'} to {old_trip.destination if old_trip else 'N/A'}. "
            f"New booking reference: {new_booking.ref}. "
        )
        if penalty_amount > 0:
            body += f"Penalty applied: ₹{penalty_amount}. "
        if amount_due > 0:
            body += f"Amount due: ₹{amount_due}. "
        elif amount_due < 0:
            body += f"Refund amount: ₹{abs(amount_due)}. "
        else:
            body += "No additional payment required. "
        
        meta = {
            "old_booking_id": str(old_booking.id),
            "old_booking_ref": old_booking.ref,
            "new_booking_id": str(new_booking.id),
            "new_booking_ref": new_booking.ref,
            "penalty_amount": penalty_amount,
            "refund_amount": refund_amount,
            "amount_due": amount_due,
        }
        notify_customer(db, customer=me, type="booking_changed", title=title, body=body, meta=meta)
    except Exception:
        pass
    
    # Try auto-allocating and confirming bookings for waitlisted customers on old trip
    try:
        from ..crud import allocate_waitlist_and_confirm
        allocated = allocate_waitlist_and_confirm(db, trip_id=old_booking.trip_id)
        if allocated:
            from ..models import Customer as CustomerModel
            for entry, b in allocated:
                cust = db.query(CustomerModel).filter(CustomerModel.id == entry.customer_id).first()
                if cust:
                    try:
                        notify_customer(
                            db,
                            customer=cust,
                            type="booking_confirmed",
                            title="Booking confirmed from waitlist",
                            body=f"We confirmed your booking {b.ref} from the waitlist.",
                            meta={"booking_id": str(b.id), "booking_ref": b.ref, "trip_id": str(b.trip_id), "waitlist_entry_id": entry.id},
                        )
                    except Exception:
                        pass
    except Exception:
        pass
    
    # Return response with all details
    return {
        "old_booking_id": str(old_booking.id),
        "old_booking_ref": old_booking.ref,
        "new_booking_id": str(new_booking.id),
        "new_booking_ref": new_booking.ref,
        "old_booking_amount": old_booking.total_amount,
        "new_booking_amount": new_booking.total_amount,
        "penalty_amount": penalty_amount,
        "refund_amount": refund_amount,
        "amount_due": amount_due,
        "pay_expires_at": pay_expires_at,
        "seats_locked": seats_info,
    }


@router.get("/dashboard", response_model=list[DashboardBooking])
def list_my_bookings(me = Depends(current_customer), db: Session = Depends(get_db)):
    bookings = (
        db.query(Booking)
        .filter(Booking.customer_id == me.id)
        .order_by(Booking.created_at.desc())
        .all()
    )
    out: list[DashboardBooking] = []
    for b in bookings:
        trip = db.query(Trip).filter(Trip.id == b.trip_id).first()
        pay = db.query(Payment).filter(Payment.booking_id == b.id).first()
        items = db.query(BookingItem).filter(BookingItem.booking_id == b.id).all()
        refund_amount = 0
        if pay and pay.state in ("completed", "refunded"):
            refund_amount = max(0, (b.total_amount or 0) - (b.penalty_amount or 0)) if b.state == "cancelled" else 0
        out.append(DashboardBooking(
            booking_id=str(b.id),
            ref=b.ref,
            state=b.state,
            total_amount=b.total_amount,
            penalty_amount=b.penalty_amount,
            created_at=b.created_at,
            trip_id=str(b.trip_id),
            mode=trip.mode if trip else "",
            origin=trip.origin if trip else "",
            destination=trip.destination if trip else "",
            depart_at=trip.depart_at if trip else None,
            arrive_at=trip.arrive_at if trip else None,
            payment_state=pay.state if pay else None,
            payment_amount=pay.amount if pay else None,
            refund_amount=refund_amount,
            items=[DashboardPassengerItem(
                seat_no=i.seat_no,
                name=i.passenger_name,
                age=i.passenger_age,
                gender=i.passenger_gender,
                nationality=i.passenger_nationality,
                id_doc=i.passenger_id_doc,
                fare_amount=i.fare_amount,
            ) for i in items]
        ))
    return out


@router.get("/history", response_model=list[DashboardBooking])
def trip_history(past_only: bool = True, me = Depends(current_customer), db: Session = Depends(get_db)):
    from datetime import datetime, timezone
    now = datetime.now(tz=timezone.utc)
    bookings = (
        db.query(Booking)
        .filter(Booking.customer_id == me.id)
        .order_by(Booking.created_at.desc())
        .all()
    )
    out: list[DashboardBooking] = []
    for b in bookings:
        trip = db.query(Trip).filter(Trip.id == b.trip_id).first()
        pay = db.query(Payment).filter(Payment.booking_id == b.id).first()
        items = db.query(BookingItem).filter(BookingItem.booking_id == b.id).all()
        # Determine if booking is in the past
        is_past = False
        if trip and trip.arrive_at:
            arr = trip.arrive_at
            arr2 = arr if arr.tzinfo else arr.replace(tzinfo=timezone.utc)
            is_past = arr2 < now
        if b.state == "cancelled":
            is_past = True
        if past_only and not is_past:
            continue
        refund_amount = 0
        if pay and pay.state in ("completed", "refunded"):
            refund_amount = max(0, (b.total_amount or 0) - (b.penalty_amount or 0)) if b.state == "cancelled" else 0
        out.append(DashboardBooking(
            booking_id=str(b.id),
            ref=b.ref,
            state=b.state,
            total_amount=b.total_amount,
            penalty_amount=b.penalty_amount,
            created_at=b.created_at,
            trip_id=str(b.trip_id),
            mode=trip.mode if trip else "",
            origin=trip.origin if trip else "",
            destination=trip.destination if trip else "",
            depart_at=trip.depart_at if trip else None,
            arrive_at=trip.arrive_at if trip else None,
            payment_state=pay.state if pay else None,
            payment_amount=pay.amount if pay else None,
            refund_amount=refund_amount,
            items=[DashboardPassengerItem(
                seat_no=i.seat_no,
                name=i.passenger_name,
                age=i.passenger_age,
                gender=i.passenger_gender,
                nationality=i.passenger_nationality,
                id_doc=i.passenger_id_doc,
                fare_amount=i.fare_amount,
            ) for i in items]
        ))
    return out


def _categorize(bookings: list[DashboardBooking]):
    from datetime import datetime, timezone
    now = datetime.now(tz=timezone.utc)
    def to_dt(v):
        if v is None:
            return None
        # Normalize to timezone-aware UTC for safe comparisons
        try:
            tz = getattr(v, "tzinfo", None)
            if tz is None:
                return v.replace(tzinfo=timezone.utc)
            return v.astimezone(timezone.utc)
        except Exception:
            return v
    upcoming = []
    current = []
    completed = []
    for b in bookings:
        if b.state == "cancelled":
            completed.append(b)
            continue
        dep = to_dt(b.depart_at)
        arr = to_dt(b.arrive_at)
        if dep and dep > now:
            upcoming.append(b)
        elif dep and arr and dep <= now <= arr:
            current.append(b)
        elif arr and arr < now:
            completed.append(b)
        else:
            # fallback: treat unknowns as upcoming
            upcoming.append(b)
    return {"upcoming": upcoming, "current": current, "completed": completed}


@router.get("/history.csv")
def trip_history_csv(category: str | None = None, me = Depends(current_customer), db: Session = Depends(get_db)):
    import io, csv
    rows = trip_history(past_only=False, me=me, db=db)
    if category in {"upcoming", "current", "completed"}:
        rows = _categorize(rows)[category]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Booking ID", "Ref", "Mode", "Origin", "Destination", "Depart at", "Arrive at", "State",
        "Created at", "Total", "Penalty", "Payment state", "Payment amount", "Refund", "Seats", "Passengers"
    ])
    for r in rows:
        seats = ", ".join([it.seat_no for it in r.items])
        pax = ", ".join([it.name for it in r.items])
        writer.writerow([
            r.booking_id,
            r.ref,
            r.mode,
            r.origin,
            r.destination,
            (r.depart_at.isoformat() if hasattr(r.depart_at, 'isoformat') else str(r.depart_at)),
            (r.arrive_at.isoformat() if hasattr(r.arrive_at, 'isoformat') else str(r.arrive_at)),
            r.state,
            (r.created_at.isoformat() if hasattr(r.created_at, 'isoformat') else str(r.created_at)),
            r.total_amount,
            r.penalty_amount or 0,
            r.payment_state or "",
            r.payment_amount or 0,
            r.refund_amount or 0,
            seats,
            pax,
        ])
    content = buf.getvalue()
    buf.close()
    fname = f"trip_history{('_' + category) if category in {'upcoming','current','completed'} else ''}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@router.get("/history.pdf")
def trip_history_pdf(category: str | None = None, me = Depends(current_customer), db: Session = Depends(get_db)):
    import io
    from datetime import datetime
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    rows = trip_history(past_only=False, me=me, db=db)
    title_suffix = ""
    if category in {"upcoming", "current", "completed"}:
        rows = _categorize(rows)[category]
        title_suffix = f" - {category.capitalize()}"
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    margin = 40
    y = height - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, f"Trip History{title_suffix}")
    c.setFont("Helvetica", 10)
    c.drawRightString(width - margin, y, datetime.now().strftime("%Y-%m-%d %H:%M"))
    y -= 24
    # Table header
    c.setFont("Helvetica-Bold", 9)
    headers = ["Ref", "Mode", "From", "To", "Depart", "Arrive", "State", "Amount"]
    col_x = [margin, margin+80, margin+120, margin+200, margin+260, margin+340, margin+420, margin+480]
    for i, h in enumerate(headers):
        c.drawString(col_x[i], y, h)
    y -= 14
    c.setFont("Helvetica", 9)
    for r in rows:
        vals = [
            r.ref,
            r.mode,
            r.origin,
            r.destination,
            (r.depart_at.isoformat() if hasattr(r.depart_at, 'isoformat') else str(r.depart_at))[:16],
            (r.arrive_at.isoformat() if hasattr(r.arrive_at, 'isoformat') else str(r.arrive_at))[:16],
            r.state,
            f"₹{r.total_amount}",
        ]
        line_height = 12
        if y < margin + 60:
            c.showPage()
            y = height - margin
            c.setFont("Helvetica-Bold", 9)
            for i, h in enumerate(headers):
                c.drawString(col_x[i], y, h)
            y -= 14
            c.setFont("Helvetica", 9)
        for i, v in enumerate(vals):
            c.drawString(col_x[i], y, str(v))
        y -= line_height
        # passengers as a second line (smaller)
        pax = ", ".join([it.name for it in r.items])
        seats = ", ".join([it.seat_no for it in r.items])
        info = f"Seats: {seats}   Passengers: {pax}"
        c.setFont("Helvetica-Oblique", 8)
        c.drawString(col_x[0], y, info[:120])
        c.setFont("Helvetica", 9)
        y -= line_height
    c.showPage()
    c.save()
    pdf = buf.getvalue()
    buf.close()
    fname = f"trip_history{('_' + category) if category in {'upcoming','current','completed'} else ''}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


# Dashboard exports (all bookings, not just history)
@router.get("/dashboard.csv")
def dashboard_csv(category: str | None = None, me = Depends(current_customer), db: Session = Depends(get_db)):
    import io, csv
    rows = list_my_bookings(me=me, db=db)
    if category in {"upcoming", "current", "completed"}:
        rows = _categorize(rows)[category]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Booking ID", "Ref", "Mode", "Origin", "Destination", "Depart at", "Arrive at", "State",
        "Created at", "Total", "Penalty", "Payment state", "Payment amount", "Refund", "Seats", "Passengers"
    ])
    for r in rows:
        seats = ", ".join([it.seat_no for it in r.items])
        pax = ", ".join([it.name for it in r.items])
        writer.writerow([
            r.booking_id,
            r.ref,
            r.mode,
            r.origin,
            r.destination,
            (r.depart_at.isoformat() if hasattr(r.depart_at, 'isoformat') else str(r.depart_at)),
            (r.arrive_at.isoformat() if hasattr(r.arrive_at, 'isoformat') else str(r.arrive_at)),
            r.state,
            (r.created_at.isoformat() if hasattr(r.created_at, 'isoformat') else str(r.created_at)),
            r.total_amount,
            r.penalty_amount or 0,
            r.payment_state or "",
            r.payment_amount or 0,
            r.refund_amount or 0,
            seats,
            pax,
        ])
    content = buf.getvalue()
    buf.close()
    fname = f"dashboard{('_' + category) if category in {'upcoming','current','completed'} else ''}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@router.get("/dashboard.pdf")
def dashboard_pdf(category: str | None = None, me = Depends(current_customer), db: Session = Depends(get_db)):
    import io
    from datetime import datetime
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    rows = list_my_bookings(me=me, db=db)
    title_suffix = ""
    if category in {"upcoming", "current", "completed"}:
        rows = _categorize(rows)[category]
        title_suffix = f" - {category.capitalize()}"
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    margin = 40
    y = height - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, f"My Dashboard{title_suffix}")
    c.setFont("Helvetica", 10)
    c.drawRightString(width - margin, y, datetime.now().strftime("%Y-%m-%d %H:%M"))
    y -= 24
    c.setFont("Helvetica-Bold", 9)
    headers = ["Ref", "Mode", "From", "To", "Depart", "Arrive", "State", "Amount"]
    col_x = [margin, margin+80, margin+120, margin+200, margin+260, margin+340, margin+420, margin+480]
    for i, h in enumerate(headers):
        c.drawString(col_x[i], y, h)
    y -= 14
    c.setFont("Helvetica", 9)
    for r in rows:
        vals = [
            r.ref,
            r.mode,
            r.origin,
            r.destination,
            (r.depart_at.isoformat() if hasattr(r.depart_at, 'isoformat') else str(r.depart_at))[:16],
            (r.arrive_at.isoformat() if hasattr(r.arrive_at, 'isoformat') else str(r.arrive_at))[:16],
            r.state,
            f"₹{r.total_amount}",
        ]
        line_height = 12
        if y < margin + 60:
            c.showPage()
            y = height - margin
            c.setFont("Helvetica-Bold", 9)
            for i, h in enumerate(headers):
                c.drawString(col_x[i], y, h)
            y -= 14
            c.setFont("Helvetica", 9)
        for i, v in enumerate(vals):
            c.drawString(col_x[i], y, str(v))
        y -= line_height
        pax = ", ".join([it.name for it in r.items])
        seats = ", ".join([it.seat_no for it in r.items])
        info = f"Seats: {seats}   Passengers: {pax}"
        c.setFont("Helvetica-Oblique", 8)
        c.drawString(col_x[0], y, info[:120])
        c.setFont("Helvetica", 9)
        y -= line_height
    c.showPage()
    c.save()
    pdf = buf.getvalue()
    buf.close()
    fname = f"dashboard{('_' + category) if category in {'upcoming','current','completed'} else ''}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@router.patch("/{booking_id:uuid}/passengers", response_model=DashboardBooking)
def edit_booking_passengers(booking_id: UUID, payload: BookingPassengerUpdateRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    try:
        booking = update_booking_passengers(db, booking_id=booking_id, customer_id=me.id, items=[i.model_dump(exclude_none=True) for i in payload.items])
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Return updated view similar to dashboard detail for that booking only
    trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
    pay = db.query(Payment).filter(Payment.booking_id == booking.id).first()
    items = db.query(BookingItem).filter(BookingItem.booking_id == booking.id).all()
    return {
        "booking_id": str(booking.id),
        "ref": booking.ref,
        "state": booking.state,
        "total_amount": booking.total_amount,
        "penalty_amount": booking.penalty_amount,
        "created_at": booking.created_at,
        "trip_id": str(booking.trip_id),
        "mode": trip.mode if trip else "",
        "origin": trip.origin if trip else "",
        "destination": trip.destination if trip else "",
        "depart_at": trip.depart_at if trip else None,
        "arrive_at": trip.arrive_at if trip else None,
        "payment_state": pay.state if pay else None,
        "payment_amount": pay.amount if pay else None,
        "items": [
            {
                "seat_no": i.seat_no,
                "name": i.passenger_name,
                "age": i.passenger_age,
                "gender": i.passenger_gender,
                "nationality": i.passenger_nationality,
                "id_doc": i.passenger_id_doc,
                "fare_amount": i.fare_amount,
            }
            for i in items
        ],
    }


# Waitlist endpoints

@router.post("/waitlist/join", response_model=WaitlistJoinResponse)
def waitlist_join(payload: WaitlistJoinRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    try:
        entry, pos = join_waitlist(db, customer_id=me.id, trip_id=payload.trip_id, desired_seats=payload.desired_seats)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return {
        "entry_id": entry.id,
        "trip_id": str(entry.trip_id),
        "desired_seats": entry.desired_seats,
        "status": entry.status,
        "position": pos,
    }


@router.get("/waitlist/{trip_id:uuid}/position", response_model=WaitlistPositionResponse)
def waitlist_get_position(trip_id: UUID, me = Depends(current_customer), db: Session = Depends(get_db)):
    pos = waitlist_position(db, customer_id=me.id, trip_id=trip_id)
    return {"trip_id": str(trip_id), "position": pos}


@router.get("/waitlist", response_model=list[WaitlistEntryRead])
def waitlist_list(me = Depends(current_customer), db: Session = Depends(get_db)):
    rows = list_my_waitlists(db, customer_id=me.id)
    out: list[dict] = []
    for entry, pos in rows:
        out.append({
            "id": entry.id,
            "trip_id": str(entry.trip_id),
            "desired_seats": entry.desired_seats,
            "status": entry.status,
            "created_at": entry.created_at,
            "position": pos,
        })
    return out

