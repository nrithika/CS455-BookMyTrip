import csv
import json
import random
from datetime import datetime, timedelta
from uuid import uuid4

from app.db import SessionLocal, Base, engine
from app import models
from app.crud import create_trip_with_seats


def parse_iso(dt: str) -> datetime:
    # Accept both Z and no-Z variants
    try:
        return datetime.fromisoformat(dt.replace("Z", "+00:00"))
    except Exception:
        raise ValueError(f"Invalid datetime format: {dt}")


def seed_customers(db, count: int = 5) -> list[models.Customer]:
    customers: list[models.Customer] = []
    for i in range(count):
        email = f"customer{i+1}+{uuid4().hex[:6]}@example.com"
        cust = models.Customer(email=email, hashed_password="$2b$12$eIXQ3YrWnH1o7W4i8gq1XeEoULk3JdxoVx2oP8tJz0oWlz4oYz0hO", is_active=True)  # dummy bcrypt
        db.add(cust)
        customers.append(cust)
    db.commit()
    for c in customers:
        db.refresh(c)
    # passenger profiles
    for c in customers:
        prof = models.PassengerProfile(
            customer_id=c.id,
            name=f"{c.email.split('@')[0].split('+')[0].title()}",
            age=random.randint(18, 60),
            gender=random.choice(["M", "F"]),
            nationality="IN",
            id_doc=f"ID{uuid4().hex[:8].upper()}",
        )
        db.add(prof)
    db.commit()
    return customers


def seed_providers(db, count: int = 3) -> list[models.ServiceProvider]:
    providers: list[models.ServiceProvider] = []
    for i in range(count):
        email = f"provider{i+1}+{uuid4().hex[:6]}@example.com"
        prov = models.ServiceProvider(
            email=email,
            hashed_password="$2b$12$eIXQ3YrWnH1o7W4i8gq1XeEoULk3JdxoVx2oP8tJz0oWlz4oYz0hO",
            is_active=True,
            legal_name=f"Provider {i+1}",
            license_id=f"LIC{uuid4().hex[:6].upper()}",
            contact_email=email,
            meta={"rating": round(random.uniform(3.5, 5.0), 1)},
        )
        db.add(prov)
        providers.append(prov)
    db.commit()
    for p in providers:
        db.refresh(p)
    return providers


def parse_stops_field(stops_field: str) -> list[dict]:
    # Format per stop token:
    # sequence:location:arrive_at:depart_at (ISO 8601 timestamps may contain ':')
    # We extract first two fields via partition, last two via rpartition.
    if not stops_field.strip():
        return []
    stops: list[dict] = []
    for token in stops_field.split("|"):
        token = token.strip()
        if not token:
            continue
        # first field
        seq_str, sep1, rem1 = token.partition(":")
        if not sep1:
            continue
        loc_str, sep2, rem2 = rem1.partition(":")
        sequence = int(seq_str.strip())
        location = loc_str.strip()
        arrive_at = None
        depart_at = None
        if rem2:
            rem2 = rem2.strip()
            arr_str = None
            dep_str = None
            if "Z:" in rem2:
                left, right = rem2.split("Z:", 1)
                arr_str = (left + "Z").strip()
                dep_str = right.strip()
            elif "+00:00:" in rem2:
                left, right = rem2.split("+00:00:", 1)
                arr_str = (left + "+00:00").strip()
                dep_str = right.strip()
            else:
                # fallback: try to split middle by first occurrence of "T" of second datetime
                # find pattern 'Z' or end of digits then colon; as last resort split half
                mid = rem2.find("T", rem2.find("T") + 1)
                if mid != -1:
                    left = rem2[:mid-1].strip()
                    right = rem2[mid-1:].strip()
                    arr_str = left
                    dep_str = right
            if arr_str:
                arrive_at = parse_iso(arr_str)
            if dep_str:
                depart_at = parse_iso(dep_str)
        stops.append({"sequence": sequence, "location": location, "arrive_at": arrive_at, "depart_at": depart_at})
    return stops


def seed_trips_from_csv(db, providers: list[models.ServiceProvider], csv_path: str) -> list[models.Trip]:
    trips: list[models.Trip] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if not rows:
        return trips
    prov_cycle = 0
    for row in rows:
        provider = providers[prov_cycle % len(providers)]
        prov_cycle += 1
        mode = row["mode"].strip().lower()
        origin = row["origin"].strip()
        destination = row["destination"].strip()
        depart_at = parse_iso(row["depart_at"].strip())
        arrive_at = parse_iso(row["arrive_at"].strip())
        base_price = int(row["base_price"].strip())
        seat_rows = int(row["seat_rows"].strip())
        seat_cols = int(row["seat_cols"].strip())
        stops = parse_stops_field(row.get("stops", ""))
        # randomly pre-occupy a few seats
        occupied_seats = []
        total = seat_rows * seat_cols
        for _ in range(min(5, total // 10)):
            r = random.randrange(seat_rows)
            c = random.randrange(seat_cols)
            seat_no = f"{r+1}{chr(ord('A')+c)}"
            occupied_seats.append({"row": r, "col": c, "seat_no": seat_no, "occupied": True})
        trip = create_trip_with_seats(
            db,
            provider_id=provider.id,
            mode=mode,
            origin=origin,
            destination=destination,
            depart_at=depart_at,
            arrive_at=arrive_at,
            base_price=base_price,
            seat_rows=seat_rows,
            seat_cols=seat_cols,
            occupied_seats=occupied_seats,
            stops=[{"sequence": s["sequence"], "location": s["location"], "arrive_at": s["arrive_at"], "depart_at": s["depart_at"]} for s in stops],
        )
        trips.append(trip)
    return trips


def seed_notifications(db, customers: list[models.Customer], providers: list[models.ServiceProvider]):
    for c in customers:
        n = models.Notification(
            customer_id=c.id,
            type="welcome",
            title="Welcome to BookYourTrip",
            body="Thanks for signing up!",
            channel="inapp",
            status="sent",
        )
        db.add(n)
    for p in providers:
        n = models.Notification(
            provider_id=p.id,
            type="provider_welcome",
            title="Welcome, Provider",
            body="Start adding services to receive bookings.",
            channel="inapp",
            status="sent",
        )
        db.add(n)
    db.commit()


def seed_bookings(db, customers: list[models.Customer], trips: list[models.Trip]):
    # Create a few confirmed bookings by directly inserting records
    for i, trip in enumerate(trips[: min(5, len(trips))]):
        customer = customers[i % len(customers)]
        ref = f"BK{int(datetime.utcnow().timestamp())}{str(trip.id)[:6]}"
        total_amount = trip.base_price * 2
        booking = models.Booking(customer_id=customer.id, trip_id=trip.id, ref=ref, state="confirmed", total_amount=total_amount, penalty_amount=0, created_at=datetime.utcnow())
        db.add(booking)
        db.flush()
        # two seats
        items = [
            models.BookingItem(booking_id=booking.id, seat_no="1A", passenger_name="Alice", passenger_age=28, passenger_gender="F", passenger_nationality="IN", fare_amount=trip.base_price),
            models.BookingItem(booking_id=booking.id, seat_no="1B", passenger_name="Bob", passenger_age=30, passenger_gender="M", passenger_nationality="IN", fare_amount=trip.base_price),
        ]
        db.add_all(items)
        payment = models.Payment(booking_id=booking.id, amount=total_amount, state="completed", provider_ref=f"PAY{uuid4().hex[:8].upper()}", completed_at=datetime.utcnow())
        db.add(payment)
    db.commit()


def main():
    print("[seed] Creating tables (if not exist)...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("[seed] Seeding customers and providers...")
        customers = seed_customers(db)
        providers = seed_providers(db)
        print("[seed] Seeding trips from data/trips.csv ...")
        trips = seed_trips_from_csv(db, providers, "data/trips.csv")
        print(f"[seed] Created {len(trips)} trips")
        print("[seed] Seeding notifications and bookings...")
        seed_notifications(db, customers, providers)
        seed_bookings(db, customers, trips)
        print("[seed] Done.")
    finally:
        db.close()


if __name__ == "__main__":
    main()


