"""
Unit tests for CRUD operations
Tests database operations for customers, providers, and trips
"""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from app.crud import (
    get_customer_by_email,
    create_customer,
    get_customer_by_id,
    set_customer_active,
    get_service_provider_by_email,
    create_service_provider,
    get_service_provider_by_id,
    set_service_provider_active,
    create_trip_with_seats,
)
from app.core.security import get_password_hash


class TestCustomerCRUD:
    """Test customer CRUD operations"""
    
    def test_create_customer(self, db: Session):
        """Test creating a new customer"""
        email = "newcustomer@example.com"
        hashed_pw = get_password_hash("password123")
        
        customer = create_customer(db, email=email, hashed_password=hashed_pw)
        
        assert customer is not None
        assert customer.id is not None
        assert customer.email == email
        assert customer.hashed_password == hashed_pw
        assert customer.is_active is True
    
    def test_get_customer_by_email(self, db: Session, test_customer):
        """Test retrieving customer by email"""
        customer = get_customer_by_email(db, test_customer.email)
        
        assert customer is not None
        assert customer.id == test_customer.id
        assert customer.email == test_customer.email
    
    def test_get_customer_by_email_not_found(self, db: Session):
        """Test that non-existent email returns None"""
        customer = get_customer_by_email(db, "nonexistent@example.com")
        
        assert customer is None
    
    def test_get_customer_by_id(self, db: Session, test_customer):
        """Test retrieving customer by ID"""
        customer = get_customer_by_id(db, test_customer.id)
        
        assert customer is not None
        assert customer.id == test_customer.id
        assert customer.email == test_customer.email
    
    def test_get_customer_by_id_not_found(self, db: Session):
        """Test that non-existent ID returns None"""
        from uuid import uuid4
        fake_id = uuid4()
        
        customer = get_customer_by_id(db, fake_id)
        
        assert customer is None
    
    def test_set_customer_active(self, db: Session, test_customer):
        """Test deactivating a customer"""
        customer = set_customer_active(db, test_customer.id, active=False)
        
        assert customer is not None
        assert customer.is_active is False
        
        # Verify in database
        db.refresh(test_customer)
        assert test_customer.is_active is False
    
    def test_set_customer_active_reactivate(self, db: Session, test_customer):
        """Test reactivating a customer"""
        # First deactivate
        set_customer_active(db, test_customer.id, active=False)
        
        # Then reactivate
        customer = set_customer_active(db, test_customer.id, active=True)
        
        assert customer.is_active is True
    
    def test_set_customer_active_not_found(self, db: Session):
        """Test that setting active status for non-existent customer returns None"""
        from uuid import uuid4
        fake_id = uuid4()
        
        result = set_customer_active(db, fake_id, active=False)
        
        assert result is None


class TestServiceProviderCRUD:
    """Test service provider CRUD operations"""
    
    def test_create_service_provider(self, db: Session):
        """Test creating a new service provider"""
        email = "newprovider@example.com"
        hashed_pw = get_password_hash("password123")
        
        provider = create_service_provider(db, email=email, hashed_password=hashed_pw)
        
        assert provider is not None
        assert provider.id is not None
        assert provider.email == email
        assert provider.hashed_password == hashed_pw
        assert provider.is_active is True
    
    def test_get_service_provider_by_email(self, db: Session, test_provider):
        """Test retrieving provider by email"""
        provider = get_service_provider_by_email(db, test_provider.email)
        
        assert provider is not None
        assert provider.id == test_provider.id
        assert provider.email == test_provider.email
    
    def test_get_service_provider_by_email_not_found(self, db: Session):
        """Test that non-existent email returns None"""
        provider = get_service_provider_by_email(db, "nonexistent@example.com")
        
        assert provider is None
    
    def test_get_service_provider_by_id(self, db: Session, test_provider):
        """Test retrieving provider by ID"""
        provider = get_service_provider_by_id(db, test_provider.id)
        
        assert provider is not None
        assert provider.id == test_provider.id
        assert provider.email == test_provider.email
    
    def test_set_service_provider_active(self, db: Session, test_provider):
        """Test deactivating a service provider"""
        provider = set_service_provider_active(db, test_provider.id, active=False)
        
        assert provider is not None
        assert provider.is_active is False


class TestTripCRUD:
    """Test trip CRUD operations"""
    
    def test_create_trip_with_seats(self, db: Session, test_provider):
        """Test creating a trip with seats"""
        future_time = datetime.now(timezone.utc) + timedelta(days=5)
        arrival_time = future_time + timedelta(hours=3)
        
        trip = create_trip_with_seats(
            db,
            provider_id=test_provider.id,
            mode="train",
            origin="Chicago",
            destination="Detroit",
            depart_at=future_time,
            arrive_at=arrival_time,
            base_price=3500,
            seat_rows=8,
            seat_cols=4,
            occupied_seats=[],
            stops=[]
        )
        
        assert trip is not None
        assert trip.id is not None
        assert trip.provider_id == test_provider.id
        assert trip.mode == "train"
        assert trip.origin == "Chicago"
        assert trip.destination == "Detroit"
        assert trip.capacity == 32  # 8 * 4
        assert trip.base_price == 3500
        assert trip.status == "active"
        assert len(trip.seats) == 32
    
    def test_create_trip_with_occupied_seats(self, db: Session, test_provider):
        """Test creating a trip with pre-occupied seats"""
        future_time = datetime.now(timezone.utc) + timedelta(days=5)
        arrival_time = future_time + timedelta(hours=3)
        
        occupied_seats = [
            {"row": 0, "col": 0, "seat_no": "1A", "occupied": True},
            {"row": 0, "col": 1, "seat_no": "1B", "occupied": True},
        ]
        
        trip = create_trip_with_seats(
            db,
            provider_id=test_provider.id,
            mode="bus",
            origin="Seattle",
            destination="Portland",
            depart_at=future_time,
            arrive_at=arrival_time,
            base_price=2500,
            seat_rows=5,
            seat_cols=4,
            occupied_seats=occupied_seats,
            stops=[]
        )
        
        assert trip is not None
        assert len(trip.seats) == 20
        
        # Check that specified seats are occupied
        occupied_count = sum(1 for seat in trip.seats if seat.is_occupied)
        assert occupied_count == 2
    
    def test_create_trip_with_stops(self, db: Session, test_provider):
        """Test creating a trip with stops"""
        future_time = datetime.now(timezone.utc) + timedelta(days=5)
        arrival_time = future_time + timedelta(hours=6)
        
        stops = [
            {
                "sequence": 1,
                "location": "Philadelphia",
                "arrive_at": future_time + timedelta(hours=2),
                "depart_at": future_time + timedelta(hours=2, minutes=15)
            },
            {
                "sequence": 2,
                "location": "Baltimore",
                "arrive_at": future_time + timedelta(hours=4),
                "depart_at": future_time + timedelta(hours=4, minutes=10)
            }
        ]
        
        trip = create_trip_with_seats(
            db,
            provider_id=test_provider.id,
            mode="bus",
            origin="New York",
            destination="Washington DC",
            depart_at=future_time,
            arrive_at=arrival_time,
            base_price=4000,
            seat_rows=10,
            seat_cols=4,
            occupied_seats=[],
            stops=stops
        )
        
        assert trip is not None
        assert len(trip.stops) == 2
        assert trip.stops[0].location == "Philadelphia"
        assert trip.stops[1].location == "Baltimore"
    
    def test_trip_capacity_calculation(self, db: Session, test_provider):
        """Test that trip capacity is correctly calculated"""
        future_time = datetime.now(timezone.utc) + timedelta(days=5)
        arrival_time = future_time + timedelta(hours=2)
        
        rows, cols = 12, 6
        
        trip = create_trip_with_seats(
            db,
            provider_id=test_provider.id,
            mode="flight",
            origin="Los Angeles",
            destination="San Francisco",
            depart_at=future_time,
            arrive_at=arrival_time,
            base_price=8000,
            seat_rows=rows,
            seat_cols=cols,
            occupied_seats=[],
            stops=[]
        )
        
        assert trip.capacity == rows * cols
        assert len(trip.seats) == rows * cols


class TestCRUDEdgeCases:
    """Test edge cases and error conditions"""
    
    def test_create_customer_unique_email(self, db: Session):
        """Test that duplicate email raises error"""
        email = "duplicate@example.com"
        hashed_pw = get_password_hash("password123")
        
        # Create first customer
        create_customer(db, email=email, hashed_password=hashed_pw)
        
        # Attempt to create second customer with same email should raise
        with pytest.raises(Exception):  # SQLAlchemy will raise IntegrityError
            create_customer(db, email=email, hashed_password=hashed_pw)
    
    def test_create_provider_unique_email(self, db: Session):
        """Test that duplicate provider email raises error"""
        email = "duplicate.provider@example.com"
        hashed_pw = get_password_hash("password123")
        
        # Create first provider
        create_service_provider(db, email=email, hashed_password=hashed_pw)
        
        # Attempt to create second provider with same email should raise
        with pytest.raises(Exception):  # SQLAlchemy will raise IntegrityError
            create_service_provider(db, email=email, hashed_password=hashed_pw)
