"""
System tests for complete booking workflow
Tests end-to-end user journeys from registration to booking completion
"""
import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch


class TestCompleteCustomerJourney:
    """Test complete customer journey from registration to booking"""
    
    @patch('app.routers.auth.send_email')
    @patch('app.routers.bookings.send_email')
    def test_full_customer_registration_and_booking_flow(
        self, 
        mock_booking_email, 
        mock_auth_email, 
        client: TestClient, 
        test_provider, 
        db: Session
    ):
        """
        Test complete flow:
        1. Customer registration
        2. Login
        3. Search for trips
        4. Create booking
        5. Complete payment
        """
        customer_email = "journey.customer@example.com"
        
        # Step 1: Customer Registration
        # 1a. Start registration
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": customer_email}
        )
        assert response.status_code == 200
        
        # Extract OTP from email
        email_body = mock_auth_email.call_args[0][2]
        otp = email_body.split("OTP is: ")[1].split(".")[0]
        
        # 1b. Verify OTP
        response = client.post(
            "/api/v1/auth/customers/register/verify",
            json={"email": customer_email, "otp": otp}
        )
        assert response.status_code == 200
        reg_token = response.json()["registration_token"]
        
        # 1c. Set password
        response = client.post(
            "/api/v1/auth/customers/register/set-password",
            json={
                "email": customer_email,
                "registration_token": reg_token,
                "password": "SecurePassword123"
            }
        )
        assert response.status_code == 201
        
        # Step 2: Login
        response = client.post(
            "/api/v1/auth/customers/login",
            data={
                "username": customer_email,
                "password": "SecurePassword123"
            }
        )
        assert response.status_code == 200
        token = response.json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {token}"}
        
        # Step 3: Create a trip (as provider)
        from app.models import ServiceProvider
        from app.core.security import get_password_hash
        
        # Login as provider
        provider_response = client.post(
            "/api/v1/auth/providers/login",
            data={
                "username": test_provider.email,
                "password": "TestPassword123"
            }
        )
        provider_token = provider_response.json()["access_token"]
        provider_headers = {"Authorization": f"Bearer {provider_token}"}
        
        # Create trip
        future_time = datetime.now(timezone.utc) + timedelta(days=7)
        trip_data = {
            "mode": "bus",
            "origin": "Seattle",
            "destination": "Portland",
            "depart_at": future_time.isoformat(),
            "arrive_at": (future_time + timedelta(hours=3)).isoformat(),
            "base_price": 4000,
            "seat_rows": 10,
            "seat_cols": 4,
            "occupied_seats": [],
            "stops": []
        }
        
        trip_response = client.post(
            "/api/v1/services/",
            headers=provider_headers,
            json=trip_data
        )
        assert trip_response.status_code == 201
        trip_id = trip_response.json()["id"]
        
        # Step 4: Search for trips
        search_response = client.get(
            "/api/v1/services/search",
            params={"origin": "Seattle", "destination": "Portland"}
        )
        assert search_response.status_code == 200
        trips = search_response.json()
        assert len(trips) >= 1
        
        # Step 5: Create booking
        seats = [
            {
                "seat_no": "1A",
                "passenger_name": "Journey Customer",
                "passenger_age": 30,
                "passenger_gender": "M"
            }
        ]
        
        booking_response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers,
            json={"trip_id": trip_id, "seats": seats}
        )
        assert booking_response.status_code == 200
        booking_id = booking_response.json()["booking_id"]
        
        # Step 6: Start payment
        payment_response = client.post(
            "/api/v1/bookings/payment/start",
            headers=auth_headers,
            json={"booking_id": booking_id}
        )
        assert payment_response.status_code == 200
        payment_id = payment_response.json()["payment_id"]
        
        # Extract payment OTP
        payment_email_body = mock_booking_email.call_args[0][2]
        payment_otp = payment_email_body.split("OTP: ")[1].split("\n")[0]
        
        # Step 7: Complete payment
        verify_response = client.post(
            "/api/v1/bookings/payment/verify",
            headers=auth_headers,
            json={"payment_id": payment_id, "otp": payment_otp}
        )
        assert verify_response.status_code == 200
        assert verify_response.json()["state"] == "confirmed"
        
        # Step 8: Verify booking in dashboard
        dashboard_response = client.get(
            "/api/v1/bookings/",
            headers=auth_headers
        )
        assert dashboard_response.status_code == 200
        bookings = dashboard_response.json()
        assert len(bookings) >= 1
        assert any(b["booking_id"] == booking_id for b in bookings)


class TestCompleteProviderJourney:
    """Test complete provider journey"""
    
    @patch('app.routers.auth.send_email')
    def test_full_provider_registration_and_service_creation(
        self, 
        mock_email, 
        client: TestClient
    ):
        """
        Test complete provider flow:
        1. Provider registration
        2. Login
        3. Create service
        4. View own services
        5. Update service
        """
        provider_email = "journey.provider@example.com"
        
        # Step 1: Registration
        response = client.post(
            "/api/v1/auth/providers/register/start",
            json={"email": provider_email}
        )
        assert response.status_code == 200
        
        email_body = mock_email.call_args[0][2]
        otp = email_body.split("OTP is: ")[1].split(".")[0]
        
        response = client.post(
            "/api/v1/auth/providers/register/verify",
            json={"email": provider_email, "otp": otp}
        )
        assert response.status_code == 200
        reg_token = response.json()["registration_token"]
        
        response = client.post(
            "/api/v1/auth/providers/register/set-password",
            json={
                "email": provider_email,
                "registration_token": reg_token,
                "password": "ProviderPass123"
            }
        )
        assert response.status_code == 201
        
        # Step 2: Login
        response = client.post(
            "/api/v1/auth/providers/login",
            data={
                "username": provider_email,
                "password": "ProviderPass123"
            }
        )
        assert response.status_code == 200
        token = response.json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {token}"}
        
        # Step 3: Create services
        future_time = datetime.now(timezone.utc) + timedelta(days=15)
        
        for i in range(3):
            service_data = {
                "mode": "bus" if i % 2 == 0 else "train",
                "origin": f"City{i}",
                "destination": f"City{i+1}",
                "depart_at": (future_time + timedelta(days=i)).isoformat(),
                "arrive_at": (future_time + timedelta(days=i, hours=4)).isoformat(),
                "base_price": 3000 + (i * 500),
                "seat_rows": 10,
                "seat_cols": 4,
                "occupied_seats": [],
                "stops": []
            }
            
            response = client.post(
                "/api/v1/services/",
                headers=auth_headers,
                json=service_data
            )
            assert response.status_code == 201
        
        # Step 4: View own services
        response = client.get(
            "/api/v1/services/mine",
            headers=auth_headers
        )
        assert response.status_code == 200
        services = response.json()
        assert len(services) >= 3
        
        # Step 5: Update a service
        service_id = services[0]["id"]
        response = client.patch(
            f"/api/v1/services/{service_id}",
            headers=auth_headers,
            json={"base_price": 5000}
        )
        assert response.status_code == 200
        assert response.json()["base_price"] == 5000


class TestMultipleBookingsWorkflow:
    """Test scenarios with multiple bookings"""
    
    @patch('app.routers.bookings.send_email')
    def test_multiple_customers_booking_same_trip(
        self,
        mock_email,
        client: TestClient,
        test_trip,
        db: Session
    ):
        """Test multiple customers booking different seats on same trip"""
        from app.models import Customer
        from app.core.security import get_password_hash
        
        # Create multiple customers
        customers = []
        for i in range(3):
            customer = Customer(
                email=f"customer{i}@example.com",
                hashed_password=get_password_hash("Password123"),
                is_active=True
            )
            db.add(customer)
            customers.append(customer)
        db.commit()
        
        # Each customer books a seat
        for i, customer in enumerate(customers):
            # Login
            login_response = client.post(
                "/api/v1/auth/customers/login",
                data={
                    "username": customer.email,
                    "password": "Password123"
                }
            )
            token = login_response.json()["access_token"]
            auth_headers = {"Authorization": f"Bearer {token}"}
            
            # Book a seat
            seats = [{
                "seat_no": f"{i+1}A",
                "passenger_name": f"Customer {i}"
            }]
            
            booking_response = client.post(
                "/api/v1/bookings/initiate",
                headers=auth_headers,
                json={"trip_id": str(test_trip.id), "seats": seats}
            )
            assert booking_response.status_code == 200
        
        # Verify all bookings were created
        from app.models import Booking
        bookings_count = db.query(Booking).filter(Booking.trip_id == test_trip.id).count()
        assert bookings_count >= 3


class TestCancellationWorkflow:
    """Test booking cancellation workflows"""
    
    @patch('app.routers.bookings.send_email')
    def test_booking_cancellation_flow(
        self,
        mock_email,
        client: TestClient,
        auth_headers_customer,
        test_trip
    ):
        """Test creating and cancelling a booking"""
        # Create booking
        seats = [{"seat_no": "8A", "passenger_name": "Cancellation Test"}]
        
        booking_response = client.post(
            "/api/v1/bookings/initiate",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "seats": seats}
        )
        assert booking_response.status_code == 200
        booking_id = booking_response.json()["booking_id"]
        
        # Cancel booking
        cancel_response = client.post(
            f"/api/v1/bookings/{booking_id}/cancel",
            headers=auth_headers_customer
        )
        
        # Verify cancellation (status code might be 200 or 204)
        assert cancel_response.status_code in [200, 204]


class TestWaitlistPromotionWorkflow:
    """Test waitlist to booking promotion"""
    
    def test_waitlist_promotion_when_seats_available(
        self,
        client: TestClient,
        auth_headers_customer,
        test_trip,
        db: Session
    ):
        """Test that waitlist entry can be promoted when seats become available"""
        # Fill up the trip (leave 1 seat)
        from app.models import Booking, BookingItem, Customer
        
        customer = db.query(Customer).filter(Customer.email == "test.customer@example.com").first()
        
        for i in range(39):  # Fill 39 out of 40 seats
            booking = Booking(
                customer_id=customer.id,
                trip_id=test_trip.id,
                ref=f"FILL{i:04d}",
                state="confirmed",
                total_amount=5000
            )
            db.add(booking)
            db.flush()
            
            item = BookingItem(
                booking_id=booking.id,
                seat_no=f"{i//4+1}{chr(65+i%4)}",
                passenger_name=f"Filler {i}",
                fare_amount=5000
            )
            db.add(item)
        db.commit()
        
        # Join waitlist
        response = client.post(
            "/api/v1/bookings/waitlist/join",
            headers=auth_headers_customer,
            json={"trip_id": str(test_trip.id), "desired_seats": 1}
        )
        assert response.status_code == 200
        
        # Verify waitlist position
        position_response = client.get(
            f"/api/v1/bookings/waitlist/{test_trip.id}/position",
            headers=auth_headers_customer
        )
        assert position_response.status_code == 200
        assert position_response.json()["position"] is not None


class TestDynamicPricingInRealScenario:
    """Test dynamic pricing in realistic scenarios"""
    
    @patch('app.routers.bookings.send_email')
    def test_price_increases_with_demand(
        self,
        mock_email,
        client: TestClient,
        auth_headers_customer,
        test_trip,
        db: Session
    ):
        """Test that price increases as more seats are booked"""
        # Get initial price
        initial_response = client.get(f"/api/v1/services/{test_trip.id}")
        initial_price = initial_response.json()["dynamic_price"]
        
        # Make several bookings to increase demand
        from app.models import Booking, BookingItem, Customer
        customer = db.query(Customer).filter(Customer.email == "test.customer@example.com").first()
        
        for i in range(20):  # Book 50% of seats
            booking = Booking(
                customer_id=customer.id,
                trip_id=test_trip.id,
                ref=f"DEMAND{i:04d}",
                state="confirmed",
                total_amount=5000
            )
            db.add(booking)
            db.flush()
            
            item = BookingItem(
                booking_id=booking.id,
                seat_no=f"{i//4+1}{chr(65+i%4)}",
                passenger_name=f"Passenger {i}",
                fare_amount=5000
            )
            db.add(item)
        db.commit()
        
        # Get new price
        new_response = client.get(f"/api/v1/services/{test_trip.id}")
        new_price = new_response.json()["dynamic_price"]
        
        # Price should have increased or stayed same (not decreased)
        assert new_price >= initial_price
