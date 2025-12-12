"""
Unit tests for pricing module
Tests dynamic pricing calculations
"""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from app.pricing import compute_dynamic_price, _count_committed_and_locked_seats
from app.models import Trip, Booking, BookingItem, SeatLock


class TestDynamicPricing:
    """Test dynamic pricing calculations"""
    
    def test_base_price_for_empty_trip(self, db: Session, test_trip: Trip):
        """Test that empty trip returns near base price"""
        price = compute_dynamic_price(db, test_trip)
        
        # Should be within reasonable range of base price
        assert price >= test_trip.base_price * 0.8
        assert price <= test_trip.base_price * 1.2
    
    def test_price_increase_with_high_occupancy(self, db: Session, test_trip: Trip, test_customer):
        """Test that high occupancy increases price"""
        # Create multiple confirmed bookings
        for i in range(30):  # 75% of 40 seats
            booking = Booking(
                customer_id=test_customer.id,
                trip_id=test_trip.id,
                ref=f"REF{i:04d}",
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
        
        price_high_occupancy = compute_dynamic_price(db, test_trip)
        
        # Price should be higher than base due to high occupancy
        assert price_high_occupancy > test_trip.base_price
    
    def test_price_with_active_locks(self, db: Session, test_trip: Trip, test_customer):
        """Test that active seat locks affect pricing"""
        future_time = datetime.now(timezone.utc) + timedelta(minutes=10)
        
        # Create active seat locks
        for i in range(15):
            booking = Booking(
                customer_id=test_customer.id,
                trip_id=test_trip.id,
                ref=f"LOCK{i:04d}",
                state="pending_payment",
                total_amount=5000
            )
            db.add(booking)
            db.flush()
            
            lock = SeatLock(
                trip_id=test_trip.id,
                booking_id=booking.id,
                customer_id=test_customer.id,
                seat_no=f"{i//4+1}{chr(65+i%4)}",
                passenger_name=f"Passenger {i}",
                expires_at=future_time
            )
            db.add(lock)
        
        db.commit()
        
        price_with_locks = compute_dynamic_price(db, test_trip)
        
        # Price should reflect the locked seats
        assert price_with_locks >= test_trip.base_price
    
    def test_price_clamp_to_max(self, db: Session, test_trip: Trip, test_customer):
        """Test that price is clamped to maximum (2x base)"""
        # Fill almost all seats
        for i in range(39):  # 97.5% occupancy
            booking = Booking(
                customer_id=test_customer.id,
                trip_id=test_trip.id,
                ref=f"REF{i:04d}",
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
        
        price = compute_dynamic_price(db, test_trip)
        
        # Should not exceed 2x base price
        assert price <= test_trip.base_price * 2.0
    
    def test_price_clamp_to_min(self, db: Session, test_trip: Trip):
        """Test that price is clamped to minimum (0.8x base)"""
        # Far future departure for early bird discount
        far_future = datetime.now(timezone.utc) + timedelta(days=30)
        test_trip.depart_at = far_future
        test_trip.arrive_at = far_future + timedelta(hours=5)
        db.commit()
        
        price = compute_dynamic_price(db, test_trip)
        
        # Should not go below 0.8x base price
        assert price >= test_trip.base_price * 0.8
    
    def test_inactive_trip_returns_base_price(self, db: Session, test_trip: Trip):
        """Test that inactive trip returns base price"""
        test_trip.status = "cancelled"
        db.commit()
        
        price = compute_dynamic_price(db, test_trip)
        
        # Inactive trips should return base price
        assert price == test_trip.base_price
    
    def test_departed_trip_returns_base_price(self, db: Session, test_trip: Trip):
        """Test that departed trip returns base price"""
        past_time = datetime.now(timezone.utc) - timedelta(hours=1)
        test_trip.depart_at = past_time
        db.commit()
        
        price = compute_dynamic_price(db, test_trip)
        
        # Departed trips should return base price
        assert price == test_trip.base_price
    
    def test_time_based_pricing_near_departure(self, db: Session, test_trip: Trip):
        """Test price increase when close to departure"""
        # Set departure to 24 hours from now
        near_future = datetime.now(timezone.utc) + timedelta(hours=24)
        test_trip.depart_at = near_future
        test_trip.arrive_at = near_future + timedelta(hours=5)
        db.commit()
        
        price = compute_dynamic_price(db, test_trip)
        
        # Should have some uplift due to time proximity
        assert price >= test_trip.base_price


class TestSeatCounting:
    """Test seat counting utility functions"""
    
    def test_count_confirmed_seats(self, db: Session, test_trip: Trip, test_customer):
        """Test counting confirmed booking seats"""
        # Create confirmed bookings
        for i in range(5):
            booking = Booking(
                customer_id=test_customer.id,
                trip_id=test_trip.id,
                ref=f"CONF{i:04d}",
                state="confirmed",
                total_amount=5000
            )
            db.add(booking)
            db.flush()
            
            item = BookingItem(
                booking_id=booking.id,
                seat_no=f"{i+1}A",
                passenger_name=f"Passenger {i}",
                fare_amount=5000
            )
            db.add(item)
        
        db.commit()
        
        confirmed, locks = _count_committed_and_locked_seats(db, trip_id=test_trip.id)
        assert confirmed == 5
        assert locks == 0
    
    def test_count_active_locks(self, db: Session, test_trip: Trip, test_customer):
        """Test counting active seat locks"""
        future_time = datetime.now(timezone.utc) + timedelta(minutes=10)
        
        # Create active locks
        for i in range(3):
            booking = Booking(
                customer_id=test_customer.id,
                trip_id=test_trip.id,
                ref=f"PEND{i:04d}",
                state="pending_payment",
                total_amount=5000
            )
            db.add(booking)
            db.flush()
            
            lock = SeatLock(
                trip_id=test_trip.id,
                booking_id=booking.id,
                customer_id=test_customer.id,
                seat_no=f"{i+1}B",
                passenger_name=f"Passenger {i}",
                expires_at=future_time
            )
            db.add(lock)
        
        db.commit()
        
        confirmed, locks = _count_committed_and_locked_seats(db, trip_id=test_trip.id)
        assert confirmed == 0
        assert locks == 3
    
    def test_ignore_expired_locks(self, db: Session, test_trip: Trip, test_customer):
        """Test that expired locks are not counted"""
        past_time = datetime.now(timezone.utc) - timedelta(minutes=10)
        
        booking = Booking(
            customer_id=test_customer.id,
            trip_id=test_trip.id,
            ref="EXPIRED001",
            state="pending_payment",
            total_amount=5000
        )
        db.add(booking)
        db.flush()
        
        lock = SeatLock(
            trip_id=test_trip.id,
            booking_id=booking.id,
            customer_id=test_customer.id,
            seat_no="1A",
            passenger_name="Test Passenger",
            expires_at=past_time
        )
        db.add(lock)
        db.commit()
        
        confirmed, locks = _count_committed_and_locked_seats(db, trip_id=test_trip.id)
        assert confirmed == 0
        assert locks == 0
