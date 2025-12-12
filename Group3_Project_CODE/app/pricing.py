from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from .models import Booking, BookingItem, SeatLock, Trip


def _count_committed_and_locked_seats(db: Session, *, trip_id) -> tuple[int, int]:
    """Return (confirmed_count, active_locks_count) for a trip."""
    confirmed_count = (
        db.query(BookingItem)
        .join(Booking, BookingItem.booking_id == Booking.id)
        .filter(Booking.trip_id == trip_id, Booking.state == "confirmed")
        .count()
    )
    now = datetime.now(tz=timezone.utc)
    active_locks_count = (
        db.query(SeatLock)
        .filter(SeatLock.trip_id == trip_id, SeatLock.expires_at > now)
        .count()
    )
    return confirmed_count, active_locks_count


def compute_dynamic_price(db: Session, trip: Trip, *, now: datetime | None = None) -> int:
    """
    Compute current dynamic price for a trip based on:
    - demand (confirmed seats and active seat locks)
    - time remaining to departure
    - availability

    Safeguards:
    - Only surge if trip is active and not departed
    - Clamp to [0.8x, 2.0x] of base price
    - Round to nearest 10 for cleaner UI
    """
    if now is None:
        now = datetime.now(tz=timezone.utc)

    base = int(trip.base_price)
    # If not active or already departed, return base price
    if getattr(trip, "status", "active") != "active" or (trip.depart_at and trip.depart_at <= now.replace(tzinfo=trip.depart_at.tzinfo)):
        return base

    capacity = max(int(trip.capacity or (trip.seat_rows * trip.seat_cols) or 0), 1)
    confirmed_count, active_locks_count = _count_committed_and_locked_seats(db, trip_id=trip.id)
    demand_units = confirmed_count + active_locks_count
    occupancy_ratio = min(demand_units / capacity, 1.0)

    # Time to departure in hours; if timezone-naive, coerce
    depart_at = trip.depart_at
    if depart_at.tzinfo is None:
        # treat as UTC if naive
        depart_at = depart_at.replace(tzinfo=timezone.utc)
    hours_to_depart = max((depart_at - now).total_seconds() / 3600.0, 0.0)

    # Factors
    # Occupancy-based uplift: up to +50% at full occupancy
    occupancy_factor = 1.0 + 0.5 * occupancy_ratio

    # Time-based factor: closer to departure, higher price (up to +30% within 48h)
    if hours_to_depart <= 48:
        tightness = 1.0 - min(hours_to_depart / 48.0, 1.0)
        time_factor = 1.0 + 0.3 * tightness
    else:
        # Early-bird mild discount for > 7 days
        time_factor = 0.9 if hours_to_depart >= 24 * 7 else 1.0

    # Availability safeguard: if >60% seats free, dampen surge
    availability_ratio = 1.0 - occupancy_ratio
    availability_factor = 1.0 - 0.2 * max(availability_ratio - 0.6, 0.0)

    raw = base * occupancy_factor * time_factor * availability_factor

    # Clamp to sensible range and round
    min_price = int(0.8 * base)
    max_price = int(2.0 * base)
    clamped = max(min(int(round(raw / 10.0) * 10), max_price), min_price)
    return clamped


def compute_dynamic_price_by_id(db: Session, *, trip_id) -> int:
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        return 0
    return compute_dynamic_price(db, trip)


def compute_segment_price(db: Session, *, trip: Trip, from_index: int, to_index: int) -> int:
    """
    Compute price for a segment [from_index, to_index) along the trip's ordered stops timeline.

    Approach:
    - Get full-trip dynamic price as baseline.
    - Estimate segment proportion by ratio of time duration between indices to total trip duration.
      Fallback to hop-count ratio when timestamps are missing.
    - Clamp segment multiplier to [0.2, 1.0] of full-trip price to keep reasonable fares.
    - Round to nearest 10.
    """
    # Guard
    try:
        si = int(from_index)
        di = int(to_index)
        if si < 0 or di <= si:
            return compute_dynamic_price(db, trip)
    except Exception:
        return compute_dynamic_price(db, trip)

    # Build full node list with (location, arrive_at, depart_at)
    stops = sorted(trip.stops or [], key=lambda s: s.sequence)
    full: list[tuple[str, datetime | None, datetime | None]] = []
    full.append((trip.origin, None, trip.depart_at))
    for s in stops:
        full.append((s.location, s.arrive_at, s.depart_at))
    full.append((trip.destination, trip.arrive_at, None))

    if di >= len(full):
        di = len(full) - 1
    if si >= di:
        return compute_dynamic_price(db, trip)

    # Helper to pick a reference time for node i (prefer depart, else arrive, else neighbor)
    def node_time(idx: int) -> datetime | None:
        loc, arr, dep = full[idx]
        if dep:
            return dep
        if arr:
            return arr
        # look back or forward
        j = idx - 1
        while j >= 0:
            if full[j][2] or full[j][1]:
                return full[j][2] or full[j][1]
            j -= 1
        j = idx + 1
        while j < len(full):
            if full[j][2] or full[j][1]:
                return full[j][2] or full[j][1]
            j += 1
        return None

    start_time = node_time(si)
    end_time = node_time(di)
    total_start = node_time(0)
    total_end = node_time(len(full) - 1)

    # Compute ratio by time when possible
    ratio = None
    try:
        if start_time and end_time and total_start and total_end:
            st = start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)
            et = end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)
            tt0 = total_start if total_start.tzinfo else total_start.replace(tzinfo=timezone.utc)
            tt1 = total_end if total_end.tzinfo else total_end.replace(tzinfo=timezone.utc)
            seg = max((et - st).total_seconds(), 0.0)
            tot = max((tt1 - tt0).total_seconds(), 1.0)
            ratio = max(min(seg / tot, 1.0), 0.0)
    except Exception:
        ratio = None

    if ratio is None:
        # Fallback: hop-count ratio by edges
        total_edges = max(len(full) - 1, 1)
        edges = max(di - si, 1)
        ratio = max(min(edges / total_edges, 1.0), 0.0)

    full_price = compute_dynamic_price(db, trip)
    # Apply multiplier with clamp and rounding
    min_mult = 0.2
    max_mult = 1.0
    segment_price = int(round(full_price * max(min(ratio, max_mult), min_mult) / 10.0) * 10)
    return max(segment_price, 0)


