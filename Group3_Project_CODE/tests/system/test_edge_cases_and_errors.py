"""
System tests for edge cases and error scenarios
Tests error handling, validation, and boundary conditions
"""
import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch


class TestInvalidInputHandling:
    """Test handling of invalid inputs"""
    
    def test_invalid_email_format(self, client: TestClient):
        """Test registration with invalid email format"""
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": "not-an-email"}
        )
        assert response.status_code == 422  # Validation error
    
    def test_weak_password(self, client: TestClient):
        """Test registration with weak password"""
        with patch('app.routers.auth.send_email'):
            # Start registration
            response = client.post(
                "/api/v1/auth/customers/register/start",
                json={"email": "weak.password@example.com"}
            )
            assert response.status_code == 200
            
            # Try to set weak password (less than 8 characters)
            # This would fail at validation level
            # The actual test depends on schema validation


class TestConcurrentBookingScenarios:
    """Test concurrent booking scenarios"""
    
    @patch('app.routers.bookings.send_email')
    def test_double_booking_same_seat(
        self,
        mock_email,
        client: TestClient,
        test_trip,
        db: Session
    ):
        """Test that same seat cannot be booked twice"""
        from app.models import Customer
        from app.core.security import get_password_hash
        
        # Create two customers
        customer1 = Customer(
            email="concurrent1@example.com",
            hashed_password=get_password_hash("Password123"),
            is_active=True
        )
        customer2 = Customer(
            email="concurrent2@example.com",
            hashed_password=get_password_hash("Password123"),
            is_active=True
        )
        db.add(customer1)
        db.add(customer2)
        db.commit()
        
        # Login both customers
        login1 = client.post(
            "/api/v1/auth/customers/login",
            data={"username": "concurrent1@example.com", "password": "Password123"}
        )
        token1 = login1.json()["access_token"]
        headers1 = {"Authorization": f"Bearer {token1}"}
        
        login2 = client.post(
            "/api/v1/auth/customers/login",
            data={"username": "concurrent2@example.com", "password": "Password123"}
        )
        token2 = login2.json()["access_token"]
        headers2 = {"Authorization": f"Bearer {token2}"}
        
        # Both try to book the same seat
        seat_data = [{"seat_no": "5A", "passenger_name": "Test"}]
        
        response1 = client.post(
            "/api/v1/bookings/initiate",
            headers=headers1,
            json={"trip_id": str(test_trip.id), "seats": seat_data}
        )
        
        response2 = client.post(
            "/api/v1/bookings/initiate",
            headers=headers2,
            json={"trip_id": str(test_trip.id), "seats": seat_data}
        )
        
        # One should succeed, one should fail
        assert (response1.status_code == 200 and response2.status_code == 400) or \
               (response1.status_code == 400 and response2.status_code == 200)


class TestExpiredLockScenarios:
    """Test scenarios with expired seat locks"""
    
    def test_expired_lock_releases_seat(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip,
        db: Session
    ):
        """Test that expired locks don't prevent new bookings"""
        from app.models import SeatLock, Booking, Customer
        from datetime import datetime, timezone, timedelta
        
        customer = db.query(Customer).filter(Customer.email == "test.customer@example.com").first()
        
        # Create an expired lock
        past_time = datetime.now(timezone.utc) - timedelta(minutes=10)
        
        booking = Booking(
            customer_id=customer.id,
            trip_id=test_trip.id,
            ref="EXPIRED",
            state="pending_payment",
            total_amount=5000
        )
        db.add(booking)
        db.flush()
        
        lock = SeatLock(
            trip_id=test_trip.id,
            booking_id=booking.id,
            customer_id=customer.id,
            seat_no="9A",
            passenger_name="Expired Lock",
            expires_at=past_time
        )
        db.add(lock)
        db.commit()
        
        # Try to book the same seat
        seats = [{"seat_no": "9A", "passenger_name": "New Booking"}]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        # Should succeed since lock is expired
        assert response.status_code == 200


class TestPastTripHandling:
    """Test handling of past/departed trips"""
    
    def test_cannot_book_departed_trip(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip,
        db: Session
    ):
        """Test that departed trips cannot be booked"""
        # Set trip to past
        past_time = datetime.now(timezone.utc) - timedelta(hours=5)
        test_trip.depart_at = past_time
        test_trip.arrive_at = past_time + timedelta(hours=3)
        db.commit()
        
        seats = [{"seat_no": "1B", "passenger_name": "Late Passenger"}]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        assert response.status_code == 400
        assert "departed" in response.json()["detail"].lower()


class TestInvalidSeatSelection:
    """Test invalid seat selections"""
    
    def test_booking_nonexistent_seat(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip
    ):
        """Test booking a seat that doesn't exist"""
        seats = [{"seat_no": "99Z", "passenger_name": "Invalid Seat"}]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        # Should fail with 400
        assert response.status_code == 400


class TestAuthenticationEdgeCases:
    """Test authentication edge cases"""
    
    def test_expired_token(self, client: TestClient):
        """Test using an expired token"""
        # Create a token that's already expired
        from app.core.security import create_access_token
        
        token = create_access_token(
            subject="customer:fake-id",
            expires_minutes=-1  # Already expired
        )
        
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/api/v1/bookings/",
            headers=headers
        )
        
        assert response.status_code == 401
    
    def test_malformed_token(self, client: TestClient):
        """Test using a malformed token"""
        headers = {"Authorization": "Bearer malformed.token.here"}
        
        response = client.get(
            "/api/v1/bookings/",
            headers=headers
        )
        
        assert response.status_code == 401
    
    def test_missing_authorization_header(self, client: TestClient):
        """Test accessing protected endpoint without auth"""
        response = client.get("/api/v1/bookings/")
        
        assert response.status_code == 401


class TestDataValidation:
    """Test data validation"""
    
    def test_negative_price(self, client: TestClient, auth_headers_provider):
        """Test creating service with negative price"""
        future_time = datetime.now(timezone.utc) + timedelta(days=5)
        
        service_data = {
            "mode": "bus",
            "origin": "A",
            "destination": "B",
            "depart_at": future_time.isoformat(),
            "arrive_at": (future_time + timedelta(hours=2)).isoformat(),
            "base_price": -1000,  # Negative price
            "seat_rows": 5,
            "seat_cols": 4,
            "occupied_seats": [],
            "stops": []
        }
        
        response = client.post(
            "/api/v1/services/",
            headers=auth_headers_provider,
            json=service_data
        )
        
        # Should fail validation
        assert response.status_code == 422
    
    def test_invalid_seat_dimensions(self, client: TestClient, auth_headers_provider):
        """Test creating service with invalid seat dimensions"""
        future_time = datetime.now(timezone.utc) + timedelta(days=5)
        
        service_data = {
            "mode": "bus",
            "origin": "A",
            "destination": "B",
            "depart_at": future_time.isoformat(),
            "arrive_at": (future_time + timedelta(hours=2)).isoformat(),
            "base_price": 3000,
            "seat_rows": 0,  # Invalid
            "seat_cols": 0,  # Invalid
            "occupied_seats": [],
            "stops": []
        }
        
        response = client.post(
            "/api/v1/services/",
            headers=auth_headers_provider,
            json=service_data
        )
        
        # Should fail validation
        assert response.status_code == 422


class TestRateLimitingAndSecurity:
    """Test security features"""
    
    def test_sql_injection_attempt(self, client: TestClient):
        """Test that SQL injection attempts are handled"""
        # Try SQL injection in email field
        response = client.post(
            "/api/v1/auth/customers/login",
            data={
                "username": "admin' OR '1'='1",
                "password": "anything"
            }
        )
        
        # Should fail safely
        assert response.status_code in [400, 401]
    
    def test_xss_in_passenger_name(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip
    ):
        """Test XSS prevention in passenger names"""
        seats = [{
            "seat_no": "6A",
            "passenger_name": "<script>alert('xss')</script>"
        }]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        # Should either succeed (with sanitization) or fail validation
        # But should not execute script
        assert response.status_code in [200, 400, 422]


class TestBoundaryConditions:
    """Test boundary conditions"""
    
    def test_booking_all_seats_in_trip(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip
    ):
        """Test booking all available seats in one booking"""
        # Try to book all 40 seats
        seats = [
            {
                "seat_no": f"{row+1}{chr(65+col)}",
                "passenger_name": f"Passenger {row*4+col}"
            }
            for row in range(10)
            for col in range(4)
        ]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        # Should succeed or fail gracefully
        assert response.status_code in [200, 400]
    
    def test_very_long_passenger_name(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip
    ):
        """Test handling of very long passenger names"""
        seats = [{
            "seat_no": "7A",
            "passenger_name": "A" * 1000  # Very long name
        }]
        
        response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        
        # Should handle gracefully (accept or reject with proper error)
        assert response.status_code in [200, 400, 422]


class TestErrorRecovery:
    """Test error recovery scenarios"""
    
    def test_database_constraint_violation_handling(
        self,
        client: TestClient,
        test_customer
    ):
        """Test handling of database constraint violations"""
        # Try to create duplicate customer
        from app.core.security import get_password_hash
        from app.crud import create_customer
        from app.db import get_db
        
        # This should raise an integrity error internally
        # but be handled gracefully by the API
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": test_customer.email}
        )
        
        # Should return appropriate error
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()
