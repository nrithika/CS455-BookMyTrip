import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from sqlalchemy.orm import Session

from ..models import Booking, BookingItem, SeatLock, Trip
from ..pricing import compute_dynamic_price


class _TripBroker:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, trip_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        async with self._lock:
            self._subscribers[trip_id].add(q)
        return q

    async def unsubscribe(self, trip_id: str, q: asyncio.Queue) -> None:
        async with self._lock:
            if trip_id in self._subscribers and q in self._subscribers[trip_id]:
                self._subscribers[trip_id].remove(q)
            if trip_id in self._subscribers and not self._subscribers[trip_id]:
                del self._subscribers[trip_id]

    async def publish(self, trip_id: str, payload: dict[str, Any]) -> None:
        # Non-blocking publish to all subscribers
        queues = list(self._subscribers.get(trip_id, set()))
        for q in queues:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                # Drop if consumer is too slow
                pass


broker = _TripBroker()


def availability_snapshot(db: Session, *, trip_id: str) -> dict[str, Any]:
    now = datetime.now(tz=timezone.utc)
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise ValueError("Trip not found")

    # Confirmed seats
    confirmed_rows = (
        db.query(BookingItem.seat_no)
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip.id, Booking.state == "confirmed")
        .all()
    )
    confirmed = [r[0] for r in confirmed_rows]

    # Active locks
    active_locks_rows = (
        db.query(SeatLock.seat_no)
        .filter(SeatLock.trip_id == trip.id, SeatLock.expires_at > now)
        .all()
    )
    locked = [r[0] for r in active_locks_rows]

    dyn_price = compute_dynamic_price(db, trip)

    return {
        "trip_id": str(trip.id),
        "dynamic_price": dyn_price,
        "occupied_seats": confirmed,
        "locked_seats": locked,
        "capacity": int(trip.capacity or (trip.seat_rows * trip.seat_cols) or 0),
        "timestamp": now.isoformat(),
    }


async def sse_stream(db: Session, *, trip_id: str, poll_interval_seconds: float = 5.0) -> AsyncGenerator[bytes, None]:
    # Send initial snapshot immediately
    last_payload = availability_snapshot(db, trip_id=trip_id)
    yield f"data: {json.dumps(last_payload)}\n\n".encode()

    q = await broker.subscribe(trip_id)
    try:
        while True:
            try:
                payload = await asyncio.wait_for(q.get(), timeout=poll_interval_seconds)
                last_payload = payload
                yield f"data: {json.dumps(payload)}\n\n".encode()
            except asyncio.TimeoutError:
                # Periodic refresh so that natural lock expirations are reflected
                fresh = availability_snapshot(db, trip_id=trip_id)
                if json.dumps(fresh, sort_keys=True) != json.dumps(last_payload, sort_keys=True):
                    last_payload = fresh
                    yield f"data: {json.dumps(fresh)}\n\n".encode()
    finally:
        await broker.unsubscribe(trip_id, q)


def publish_trip_availability(db: Session, *, trip_id: str) -> None:
    try:
        payload = availability_snapshot(db, trip_id=trip_id)
    except Exception:
        return
    # Fire and forget; no need to await in sync context
    loop = None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        loop.create_task(broker.publish(trip_id, payload))
    else:
        # Best effort synchronous publish
        asyncio.run(broker.publish(trip_id, payload))


