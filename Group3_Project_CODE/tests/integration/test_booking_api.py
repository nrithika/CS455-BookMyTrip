"""
Integration tests for booking API endpoints
Tests booking creation, payment, and management
"""
import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch

from app.models import Booking, Payment, SeatLock


class TestBookingInitiation:
    """Test booking initiation"""
    
    def test_initiate_booking_success(self, client: TestClient, auth_headers_customer, test_trip):
        """Test successful booking initiation"""
        seats = [
            {
                "seat_no": "1A",
                "passenger_name": "John Doe",
                "passenger_age": 30,
                "passenger_gender": "M",
                "passenger_nationality": "USA"
            }
        ]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "booking_id" in data
        assert "ref" in data
        assert data["amount"] > 0
        assert "pay_expires_at" in data
        assert len(data["seats_locked"]) == 1
    
    def test_initiate_booking_multiple_seats(self, client: TestClient, auth_headers_customer, test_trip):
        """Test booking multiple seats"""
        seats = [
            {
                "seat_no": "2A",
                "passenger_name": "Alice Smith",
                "passenger_age": 25
            },
            {
                "seat_no": "2B",
                "passenger_name": "Bob Smith",
                "passenger_age": 28
            }
        ]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["seats_locked"]) == 2
    
    def test_initiate_booking_nonexistent_trip(self, client: TestClient, auth_headers_customer):
        """Test booking with non-existent trip"""
        from uuid import uuid4
        fake_trip_id = str(uuid4())
        
        seats = [{"seat_no": "1A", "passenger_name": "Test User"}]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": fake_trip_id, "seats": seats}
        )
        
        assert response.status_code == 404
    
    def test_initiate_booking_inactive_trip(self, client: TestClient, auth_headers_customer, test_trip, db: Session):
        """Test booking with inactive trip"""
        test_trip.status = "cancelled"
        db.commit()
        
        seats = [{"seat_no": "1A", "passenger_name": "Test User"}]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        assert response.status_code == 400
        assert "not bookable" in response.json()["detail"]
    
    def test_initiate_booking_no_seats(self, client: TestClient, auth_headers_customer, test_trip):
        """Test booking with no seats selected"""
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": []}
        )
        
        assert response.status_code == 400
        assert "No seats" in response.json()["detail"]
    
    def test_initiate_booking_unauthorized(self, client: TestClient, test_trip):
        """Test booking without authentication"""
        seats = [{"seat_no": "1A", "passenger_name": "Test User"}]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        assert response.status_code == 401


class TestPaymentFlow:
    """Test payment flow"""
    
    @patch('app.routers.bookings.send_email')
    def test_start_payment(self, mock_send_email, client: TestClient, auth_headers_customer, test_trip, db: Session):
        """Test starting payment"""
        # First create a booking
        seats = [{"seat_no": "3A", "passenger_name": "Payment Tester"}]
        
        booking_response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        booking_id = booking_response.json()["booking_id"]
        
        # Start payment
        response = client.post(
            "/api/v1/bookings/payment/start",
            headers=auth_headers_customer,
            json={"booking_id": booking_id}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "payment_id" in data
        assert data["amount"] > 0
        assert data["otp_sent"] is True
        assert mock_send_email.called
    
    @patch('app.routers.bookings.send_email')
    def test_complete_payment_with_otp(self, mock_send_email, client: TestClient, auth_headers_customer, test_trip, db: Session):
        """Test completing payment with OTP"""
        # Create booking
        seats = [{"seat_no": "4A", "passenger_name": "Complete Payment"}]
        
        booking_response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        booking_id = booking_response.json()["booking_id"]
        
        # Start payment
        payment_response = client.post(
            "/api/v1/bookings/payment/start",
            headers=auth_headers_customer,
            json={"booking_id": booking_id}
        )
        payment_id = payment_response.json()["payment_id"]
        
        # Extract OTP from email
        email_body = mock_send_email.call_args[0][2]
        otp = email_body.split("OTP: ")[1].split("\n")[0]
        
        # Verify payment
        verify_response = client.post(
            "/api/v1/bookings/payment/verify",
            headers=auth_headers_customer,
            json={"payment_id": payment_id, "otp": otp}
        )
        
        assert verify_response.status_code == 200
        data = verify_response.json()
        assert data["state"] == "confirmed"
    
    def test_payment_invalid_otp(self, client: TestClient, auth_headers_customer, test_trip, db: Session):
        """Test payment with invalid OTP"""
        # Create booking and start payment
        seats = [{"seat_no": "5A", "passenger_name": "Invalid OTP Test"}]
        
        booking_response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        booking_id = booking_response.json()["booking_id"]
        
        with patch('app.routers.bookings.send_email'):
            payment_response = client.post(
                "/api/v1/bookings/payment/start",
                headers=auth_headers_customer,
                json={"booking_id": booking_id}
            )
        
        payment_id = payment_response.json()["payment_id"]
        
        # Try with wrong OTP
        verify_response = client.post(
            "/api/v1/bookings/payment/verify",
            headers=auth_headers_customer,
            json={"payment_id": payment_id, "otp": "999999"}
        )
        
        assert verify_response.status_code == 400


class TestPassengerProfiles:
    """Test passenger profile management"""
    
    def test_create_passenger_profile(self, client: TestClient, auth_headers_customer):
        """Test creating a passenger profile"""
        response = client.post(
            "/api/v1/bookings/passengers",
            headers=auth_headers_customer,
            json={
                "name": "Jane Doe",
                "age": 35,
                "gender": "F",
                "nationality": "USA",
                "id_doc": "ID123456"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Jane Doe"
        assert data["age"] == 35
        assert "id" in data
    
    def test_list_passenger_profiles(self, client: TestClient, auth_headers_customer):
        """Test listing passenger profiles"""
        # Create some profiles
        for i in range(3):
            client.post(
                "/api/v1/bookings/passengers",
                headers=auth_headers_customer,
                json={
                    "name": f"Passenger {i}",
                    "age": 20 + i
                }
            )
        
        # List profiles
        response = client.get(
            "/api/v1/bookings/passengers",
            headers=auth_headers_customer
        )
        
        assert response.status_code == 200
        profiles = response.json()
        assert len(profiles) >= 3


class TestBookingDashboard:
    """Test booking dashboard/listing"""
    
    def test_get_my_bookings(self, client: TestClient, auth_headers_customer, test_trip, db: Session):
        """Test retrieving customer's bookings"""
        # Create a booking
        seats = [{"seat_no": "6A", "passenger_name": "Dashboard Test"}]
        
        client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        # Get bookings
        response = client.get(
            "/api/v1/bookings/dashboard",
            headers=auth_headers_customer
        )
        
        assert response.status_code == 200
        bookings = response.json()
        assert len(bookings) >= 1
        assert "booking_id" in bookings[0]
        assert "trip_id" in bookings[0]
    
    def test_get_booking_via_dashboard(self, client: TestClient, auth_headers_customer, test_trip):
        """Test booking appears in dashboard list as detail endpoint doesn't exist"""
        seats = [{"seat_no": "7A", "passenger_name": "Detail Test"}]
        booking_response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        booking_id = booking_response.json()["booking_id"]
        response = client.get(
            "/api/v1/bookings/dashboard",
            headers=auth_headers_customer
        )
        assert response.status_code == 200
        bookings = response.json()
        assert any(b["booking_id"] == booking_id for b in bookings)


class TestWaitlist:
    """Test waitlist functionality"""
    
    def test_join_waitlist(self, client: TestClient, auth_headers_customer, test_trip):
        """Test joining a waitlist"""
        response = client.post(
            "/api/v1/bookings/waitlist/join",
            headers=auth_headers_customer,
            json={
                "trip_id": str(test_trip.id),
                "desired_seats": 2
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["trip_id"] == str(test_trip.id)
        assert data["desired_seats"] == 2
        assert "position" in data
    
    def test_get_waitlist_position(self, client: TestClient, auth_headers_customer, test_trip):
        """Test getting waitlist position"""
        # Join waitlist first
        client.post(
            "/api/v1/bookings/waitlist/join",
            headers=auth_headers_customer,
            json={
                "trip_id": str(test_trip.id),
                "desired_seats": 1
            }
        )
        
        # Get position
        response = client.get(
            f"/api/v1/bookings/waitlist/{test_trip.id}/position",
            headers=auth_headers_customer
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["trip_id"] == str(test_trip.id)
        assert data["position"] is not None
    
    def test_list_my_waitlists(self, client: TestClient, auth_headers_customer, test_trip):
        """Test listing customer's waitlist entries"""
        # Join waitlist
        client.post(
            "/api/v1/bookings/waitlist/join",
            headers=auth_headers_customer,
            json={
                "trip_id": str(test_trip.id),
                "desired_seats": 1
            }
        )
        
        # List waitlists
        response = client.get(
            "/api/v1/bookings/waitlist",
            headers=auth_headers_customer
        )
        
        assert response.status_code == 200
        waitlists = response.json()
        assert len(waitlists) >= 1
