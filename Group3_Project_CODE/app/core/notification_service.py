from __future__ import annotations

from typing import Iterable, Literal

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from .config import settings
from .email_service import send_email
from ..models import Notification, Customer, ServiceProvider, Booking, Trip


Channel = Literal["email", "sms", "push", "inapp"]


def _now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)


def _get_customer_channels(db: Session, customer: Customer, prefer: Iterable[Channel] | None = None) -> list[Channel]:
    # Default channels
    channels: list[Channel] = ["email", "inapp"]
    try:
        prof = getattr(customer, "profile", None)
        if prof and isinstance(getattr(prof, "preferences", {}), dict):
            prefs = prof.preferences or {}
            preferred = prefs.get("notification_channels")
            if isinstance(preferred, list) and preferred:
                # Validate values
                valid = [c for c in preferred if c in ("email", "sms", "push", "inapp")]
                if valid:
                    channels = list(dict.fromkeys(valid))  # preserve order, unique
    except Exception:
        pass
    if prefer:
        # Allow caller to enforce/override ordering
        prefer_list = [c for c in prefer if c in ("email", "sms", "push", "inapp")]
        if prefer_list:
            channels = prefer_list
    return channels


def _get_provider_channels(db: Session, provider: ServiceProvider, prefer: Iterable[Channel] | None = None) -> list[Channel]:
    # Providers default to in-app only; email optional via contact_email
    channels: list[Channel] = ["inapp", "email"]
    if prefer:
        prefer_list = [c for c in prefer if c in ("email", "sms", "push", "inapp")]
        if prefer_list:
            channels = prefer_list
    return channels


def _send_sms(phone: str, body: str) -> bool:
    if not phone:
        return False
    # If Twilio not configured, just log for dev
    if not (getattr(settings, "twilio_account_sid", None) and getattr(settings, "twilio_auth_token", None) and getattr(settings, "twilio_from", None)):
        print(f"[DEV SMS] To: {phone}\n{body}")
        return True
    try:
        from twilio.rest import Client  # type: ignore
    except Exception as exc:  # pragma: no cover
        print(f"[SMS] Twilio not installed: {exc}")
        return False
    try:
        client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
        client.messages.create(
            body=body,
            from_=settings.twilio_from,
            to=phone,
        )
        return True
    except Exception as exc:
        print(f"[SMS] Send failed: {exc}")
        return False


def _send_push(token: str, title: str, body: str) -> bool:
    if not token:
        return False
    # If FCM not configured, just log for dev
    if not getattr(settings, "fcm_service_account_json", None):
        print(f"[DEV PUSH] To: {token}\n{title}\n{body}")
        return True
    try:
        import json
        import firebase_admin  # type: ignore
        from firebase_admin import credentials, messaging  # type: ignore
        if not firebase_admin._apps:  # type: ignore[attr-defined]
            cred_dict = json.loads(settings.fcm_service_account_json)
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
        message = messaging.Message(
            token=token,
            notification=messaging.Notification(title=title, body=body),
        )
        messaging.send(message)
        return True
    except Exception as exc:  # pragma: no cover
        print(f"[PUSH] Send failed: {exc}")
        return False


def _record_notification(
    db: Session,
    *,
    channel: Channel,
    type: str,
    title: str,
    body: str,
    customer_id=None,
    provider_id=None,
    status: str,
    meta: dict | None = None,
) -> Notification:
    notif = Notification(
        customer_id=customer_id,
        provider_id=provider_id,
        type=type,
        title=title,
        body=body,
        channel=channel,
        status=status,
        sent_at=_now_utc(),
        meta=meta or {},
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def notify_customer(
    db: Session,
    *,
    customer: Customer,
    type: str,
    title: str,
    body: str,
    prefer: Iterable[Channel] | None = None,
    meta: dict | None = None,
) -> list[Notification]:
    """Send notifications to a customer across preferred channels and record them."""
    channels = _get_customer_channels(db, customer, prefer)
    created: list[Notification] = []
    # Access optional contact details from profile.preferences
    prof = getattr(customer, "profile", None)
    prefs = getattr(prof, "preferences", {}) if prof else {}
    phone = prefs.get("phone") if isinstance(prefs, dict) else None
    push_token = prefs.get("push_token") if isinstance(prefs, dict) else None

    for ch in channels:
        ok = True
        if ch == "email":
            try:
                send_email(title, customer.email, body)
                ok = True
            except Exception:
                ok = False
        elif ch == "sms":
            ok = _send_sms(phone or "", body)
        elif ch == "push":
            ok = _send_push(push_token or "", title, body)
        elif ch == "inapp":
            ok = True  # purely DB-backed
        created.append(
            _record_notification(
                db,
                channel=ch,
                type=type,
                title=title,
                body=body,
                customer_id=customer.id,
                provider_id=None,
                status="sent" if ok else "failed",
                meta=meta,
            )
        )
    return created


def notify_provider(
    db: Session,
    *,
    provider: ServiceProvider,
    type: str,
    title: str,
    body: str,
    prefer: Iterable[Channel] | None = None,
    meta: dict | None = None,
) -> list[Notification]:
    channels = _get_provider_channels(db, provider, prefer)
    created: list[Notification] = []
    phone = None
    push_token = None
    contact_email = getattr(provider, "contact_email", None) or provider.email

    for ch in channels:
        ok = True
        if ch == "email":
            try:
                send_email(title, contact_email, body)
                ok = True
            except Exception:
                ok = False
        elif ch == "sms":
            ok = _send_sms(phone or "", body)
        elif ch == "push":
            ok = _send_push(push_token or "", title, body)
        elif ch == "inapp":
            ok = True
        created.append(
            _record_notification(
                db,
                channel=ch,
                type=type,
                title=title,
                body=body,
                customer_id=None,
                provider_id=provider.id,
                status="sent" if ok else "failed",
                meta=meta,
            )
        )
    return created


def notify_customers_on_trip_change(
    db: Session,
    *,
    trip: Trip,
    change_type: Literal["rescheduled", "cancelled"],
    previous_depart_at=None,
    previous_arrive_at=None,
) -> int:
    """Notify all customers with confirmed bookings on a trip when rescheduled or cancelled.

    Returns the number of customers notified.
    """
    # All confirmed bookings for this trip
    confirmed = db.query(Booking).filter(Booking.trip_id == trip.id, Booking.state == "confirmed").all()
    if not confirmed:
        return 0
    title = "Trip update"
    if change_type == "cancelled":
        body = (
            f"Your {trip.mode} from {trip.origin} to {trip.destination} has been cancelled. "
            "Please visit your dashboard for options."
        )
    else:
        body = (
            f"Your {trip.mode} from {trip.origin} to {trip.destination} has been rescheduled to depart at {trip.depart_at}. "
            "Please review your booking."
        )
    meta = {
        "trip_id": str(trip.id),
        "change_type": change_type,
        "previous_depart_at": getattr(previous_depart_at, "isoformat", lambda: previous_depart_at)(),
        "previous_arrive_at": getattr(previous_arrive_at, "isoformat", lambda: previous_arrive_at)(),
    }
    # Unique customers
    cust_ids = {b.customer_id for b in confirmed}
    from ..models import Customer as CustomerModel
    customers = db.query(CustomerModel).filter(CustomerModel.id.in_(list(cust_ids))).all()
    count = 0
    for c in customers:
        notify_customer(db, customer=c, type=f"trip_{change_type}", title=title, body=body, meta=meta)
        count += 1
    return count


