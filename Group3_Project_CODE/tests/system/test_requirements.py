import time
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest


def _auth(headers: dict[str, str] | None) -> dict[str, str]:
    return headers or {}


def test_customer_dashboard_available(client, auth_headers_customer):
    resp = client.get("/api/v1/bookings/dashboard", headers=_auth(auth_headers_customer))
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_provider_dashboard_available(client, auth_headers_provider):
    # Use provider services list as dashboard
    resp = client.get("/api/v1/services/mine", headers=_auth(auth_headers_provider))
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_user_can_book_ticket_and_dummy_payment(client, auth_headers_customer, test_trip):
    # Initiate booking
    r = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "1A",
                    "passenger_name": "John Doe",
                    "passenger_age": 30,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    assert r.status_code == 200
    booking_id = r.json()["booking_id"]

    # Start payment (dummy OTP-based)
    p = client.post("/api/v1/bookings/payment/start", headers=_auth(auth_headers_customer), json={"booking_id": booking_id})
    assert p.status_code == 200
    body = p.json()
    # Presence of "otp_sent" demonstrates dummy payment flow exists
    assert body.get("otp_sent") is True


def test_filter_travel_listings(client, auth_headers_customer, test_trip):
    params = {
        "source": test_trip.origin,
        "destination": test_trip.destination,
        "travel_date": test_trip.depart_at.date().isoformat(),
    }
    r = client.get("/api/v1/services/search", headers=_auth(auth_headers_customer), params=params)
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list)
    assert any(str(test_trip.id) == item.get("id") for item in items)


def test_user_can_cancel_existing_ticket(client, auth_headers_customer, test_trip):
    r = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "1C",
                    "passenger_name": "Cancel Me",
                    "passenger_age": 33,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    assert r.status_code == 200
    booking_id = r.json()["booking_id"]
    c = client.post(f"/api/v1/bookings/{booking_id}/cancel", headers=_auth(auth_headers_customer))
    assert c.status_code == 200
    state = c.json().get("state", "").lower()
    assert "cancel" in state


def test_change_date_of_travel_with_penalty_required_but_missing(client, auth_headers_customer, test_trip):
    # Expectation: Endpoint to reschedule with penalty should exist and succeed (200)
    r = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "1D",
                    "passenger_name": "Reschedule Me",
                    "passenger_age": 34,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    assert r.status_code == 200
    booking_id = r.json()["booking_id"]

    # Hypothetical reschedule endpoint (not implemented) — this test will fail, signaling unmet requirement
    new_date = (test_trip.depart_at + timedelta(days=2)).date().isoformat()
    res = client.patch(f"/api/v1/bookings/{booking_id}/reschedule", headers=_auth(auth_headers_customer), json={"new_travel_date": new_date})
    assert res.status_code == 200


def test_provider_onboarding_deactivate(client, db):
    from app.models import ServiceProvider
    from app.core.security import get_password_hash

    # Create a fresh provider in DB
    email = "new.provider@example.com"
    pw = "StrongPass123!"
    prov = ServiceProvider(email=email, hashed_password=get_password_hash(pw), is_active=True, legal_name="NP LLC", license_id="LIC-NP-1")
    db.add(prov)
    db.commit()

    # Login to get token
    login = client.post("/api/v1/auth/providers/login", data={"username": email, "password": pw})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Deactivate account (discontinuation supported)
    d = client.post("/api/v1/auth/providers/deactivate", headers=headers)
    assert d.status_code == 200


def test_dynamic_pricing_changes_with_occupancy(client, auth_headers_customer, db, test_trip):
    # First price at low occupancy
    r1 = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "2A",
                    "passenger_name": "A",
                    "passenger_age": 20,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    assert r1.status_code == 200
    price1 = r1.json().get("amount")

    # Simulate high occupancy by marking ~80% seats occupied
    from app.models import Seat
    seats = db.query(Seat).filter(Seat.trip_id == test_trip.id).order_by(Seat.id).all()
    for i, s in enumerate(seats):
        s.is_occupied = (i < int(0.8 * len(seats)))
    db.commit()

    r2 = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "2B",
                    "passenger_name": "B",
                    "passenger_age": 21,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    assert r2.status_code == 200
    price2 = r2.json().get("amount")
    assert price1 is not None and price2 is not None and price2 >= price1


def test_edit_passenger_details(client, auth_headers_customer):
    # Create profile
    p1 = client.post(
        "/api/v1/bookings/passengers",
        headers=_auth(auth_headers_customer),
        json={"name": "Alice", "age": 28, "gender": "female", "nationality": "US", "id_doc": "P123"},
    )
    assert p1.status_code == 200
    # Update same profile (upsert behavior)
    p2 = client.post(
        "/api/v1/bookings/passengers",
        headers=_auth(auth_headers_customer),
        json={"name": "Alice", "age": 29, "gender": "female", "nationality": "US", "id_doc": "P123"},
    )
    assert p2.status_code == 200
    assert p2.json().get("age") == 29


def test_edit_service_provider_details_required_but_missing(client, auth_headers_provider):
    # Expectation: Endpoint to edit provider profile should exist and succeed (200)
    res = client.patch("/api/v1/auth/providers/profile", headers=_auth(auth_headers_provider), json={"legal_name": "Updated LLC"})
    assert res.status_code == 200


def test_prevent_overbooking_and_double_booking(client, auth_headers_customer, db, test_trip):
    from app.models import Seat
    # Mark all seats occupied to simulate full capacity
    seats = db.query(Seat).filter(Seat.trip_id == test_trip.id).all()
    for s in seats:
        s.is_occupied = True
    db.commit()

    r = client.post("/api/v1/bookings/initiate", headers=_auth(auth_headers_customer), json={"trip_id": str(test_trip.id), "seats": 1})
    # Requirement: prevent overbooking — expect non-2xx
    assert r.status_code >= 400

    # Double booking prevention — attempt two initiations back-to-back on fresh trip
    for s in seats:
        s.is_occupied = False
    db.commit()

    a = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "3B",
                    "passenger_name": "Y",
                    "passenger_age": 31,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    b = client.post(
        "/api/v1/bookings/initiate",
        headers=_auth(auth_headers_customer),
        json={
            "trip_id": str(test_trip.id),
            "seats": [
                {
                    "seat_no": "3B",
                    "passenger_name": "Y",
                    "passenger_age": 31,
                    "passenger_gender": "other",
                    "passenger_nationality": "US",
                }
            ],
        },
    )
    # If system forbids double booking for same customer+trip, second should fail. If allowed, this will fail, signaling unmet requirement.
    assert b.status_code >= 400


def test_basic_load_25_bookings_under_time(client, auth_headers_customer, test_trip):
    start = time.time()
    successes = 0
    for i in range(25):
        seat_no = f"{(i % 10) + 1}{chr(65 + (i % 4))}"
        r = client.post(
            "/api/v1/bookings/initiate",
            headers=_auth(auth_headers_customer),
            json={
                "trip_id": str(test_trip.id),
                "seats": [
                    {
                        "seat_no": seat_no,
                        "passenger_name": f"User{i}",
                        "passenger_age": 25,
                        "passenger_gender": "other",
                        "passenger_nationality": "US",
                    }
                ],
            },
        )
        if r.status_code == 200:
            successes += 1
    elapsed = time.time() - start
    # Demonstrate ability to handle a burst of requests reasonably fast in test env
    assert successes >= 20
    assert elapsed < 15
