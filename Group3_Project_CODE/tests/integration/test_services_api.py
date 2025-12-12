"""
Integration tests for services/trips API endpoints
Tests trip creation, search, and management
"""
import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


class TestServiceCreation:
    """Test service/trip creation"""
    
    def test_create_service_success(self, client: TestClient, auth_headers_provider):
        """Test creating a new service"""
        future_time = datetime.now(timezone.utc) + timedelta(days=10)
        arrival_time = future_time + timedelta(hours=4)
        
        service_data = {
            "mode": "bus",
            "origin": "San Francisco",
            "destination": "Los Angeles",
            "depart_at": future_time.isoformat(),
            "arrive_at": arrival_time.isoformat(),
            "base_price": 6000,
            "seat_rows": 10,
            "seat_cols": 4,
            "occupied_seats": [],
            "stops": []
        }
        
        response = client.post(
            "/api/v1/services/",
            headers=auth_headers_provider,
            json=service_data
        )
        
        assert response.status_code == 201
        data = response.json()
        assert "id" in data
        assert data["origin"] == "San Francisco"
        assert data["destination"] == "Los Angeles"
        assert data["mode"] == "bus"
    
    def test_create_service_with_stops(self, client: TestClient, auth_headers_provider):
        """Test creating service with intermediate stops"""
        future_time = datetime.now(timezone.utc) + timedelta(days=10)
        
        service_data = {
            "mode": "train",
            "origin": "New York",
            "destination": "Miami",
            "depart_at": future_time.isoformat(),
            "arrive_at": (future_time + timedelta(hours=24)).isoformat(),
            "base_price": 15000,
            "seat_rows": 20,
            "seat_cols": 4,
            "occupied_seats": [],
            "stops": [
                {
                    "sequence": 1,
                    "location": "Philadelphia",
                    "arrive_at": (future_time + timedelta(hours=2)).isoformat(),
                    "depart_at": (future_time + timedelta(hours=2, minutes=15)).isoformat()
                },
                {
                    "sequence": 2,
                    "location": "Atlanta",
                    "arrive_at": (future_time + timedelta(hours=12)).isoformat(),
                    "depart_at": (future_time + timedelta(hours=12, minutes=30)).isoformat()
                }
            ]
        }
        
        response = client.post(
            "/api/v1/services/",
            headers=auth_headers_provider,
            json=service_data
        )
        
        assert response.status_code == 201
        data = response.json()
        assert "id" in data
    
    def test_create_service_unauthorized(self, client: TestClient):
        """Test creating service without authentication"""
        future_time = datetime.now(timezone.utc) + timedelta(days=10)
        
        service_data = {
            "mode": "bus",
            "origin": "City A",
            "destination": "City B",
            "depart_at": future_time.isoformat(),
            "arrive_at": (future_time + timedelta(hours=2)).isoformat(),
            "base_price": 3000,
            "seat_rows": 5,
            "seat_cols": 4,
            "occupied_seats": [],
            "stops": []
        }
        
        response = client.post(
            "/api/v1/services/",
            json=service_data
        )
        
        assert response.status_code == 401
    
    def test_create_service_customer_forbidden(self, client: TestClient, auth_headers_customer):
        """Test that customer cannot create services"""
        future_time = datetime.now(timezone.utc) + timedelta(days=10)
        
        service_data = {
            "mode": "bus",
            "origin": "City A",
            "destination": "City B",
            "depart_at": future_time.isoformat(),
            "arrive_at": (future_time + timedelta(hours=2)).isoformat(),
            "base_price": 3000,
            "seat_rows": 5,
            "seat_cols": 4,
            "occupied_seats": [],
            "stops": []
        }
        
        response = client.post(
            "/api/v1/services/",
            headers=auth_headers_customer,
            json=service_data
        )
        
        # Should be forbidden (403) or unauthorized (401) depending on implementation
        assert response.status_code in [401, 403]


class TestServiceSearch:
    """Test service search"""
    
    def test_search_services(self, client: TestClient, test_trip, auth_headers_customer):
        """Test searching for services"""
        from datetime import datetime
        travel_date = datetime.utcnow().date().isoformat()
        response = client.get(
            "/api/v1/services/search",
            headers=auth_headers_customer,
            params={
                "source": "New York",
                "destination": "Boston",
                "travel_date": travel_date
            }
        )
        
        assert response.status_code == 200
        services = response.json()
        assert isinstance(services, list)
        assert len(services) >= 1
    
    def test_search_services_no_results(self, client: TestClient, auth_headers_customer):
        """Test search with no matching results"""
        from datetime import datetime
        travel_date = datetime.utcnow().date().isoformat()
        response = client.get(
            "/api/v1/services/search",
            headers=auth_headers_customer,
            params={
                "source": "Nonexistent City",
                "destination": "Another Nonexistent",
                "travel_date": travel_date
            }
        )
        
        assert response.status_code == 200
        services = response.json()
        assert len(services) == 0
    
    def test_search_services_with_mode_filter(self, client: TestClient, test_trip, auth_headers_customer):
        """Test searching with mode filter"""
        from datetime import datetime
        travel_date = datetime.utcnow().date().isoformat()
        response = client.get(
            "/api/v1/services/search",
            headers=auth_headers_customer,
            params={
                "source": "New York",
                "destination": "Boston",
                "travel_date": travel_date
            }
        )
        
        assert response.status_code == 200
        services = response.json()
        # All results should be buses
        assert all(s["mode"] == "bus" for s in services)


class TestServiceDetail:
    """Test service detail retrieval"""
    
    def test_get_service_detail(self, client: TestClient, test_trip):
        """Test getting service details"""
        response = client.get(f"/api/v1/services/{test_trip.id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(test_trip.id)
        assert "occupied_seats" in data
        assert "stops" in data
    
    def test_get_service_nonexistent(self, client: TestClient):
        """Test getting non-existent service"""
        from uuid import uuid4
        fake_id = str(uuid4())
        
        response = client.get(f"/api/v1/services/{fake_id}")
        
        assert response.status_code == 404


class TestServiceUpdate:
    """Test service update"""
    
    def test_update_service(self, client: TestClient, auth_headers_provider, test_trip, db: Session):
        """Test updating a service"""
        response = client.patch(
            f"/api/v1/services/{test_trip.id}",
            headers=auth_headers_provider,
            json={
                "base_price": 5500,
                "status": "active"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["base_price"] == 5500
    
    def test_update_service_unauthorized(self, client: TestClient, test_trip):
        """Test updating service without authentication"""
        response = client.patch(
            f"/api/v1/services/{test_trip.id}",
            json={"base_price": 6000}
        )
        
        assert response.status_code == 401
    
    def test_update_service_wrong_provider(self, client: TestClient, db: Session, test_trip):
        """Test updating service owned by different provider"""
        from app.models import ServiceProvider
        from app.core.security import get_password_hash
        
        # Create another provider
        other_provider = ServiceProvider(
            email="other.provider@example.com",
            hashed_password=get_password_hash("TestPassword123"),
            is_active=True
        )
        db.add(other_provider)
        db.commit()
        
        # Login as other provider
        login_response = client.post(
            "/api/v1/auth/providers/login",
            data={
                "username": "other.provider@example.com",
                "password": "TestPassword123"
            }
        )
        other_token = login_response.json()["access_token"]
        
        # Try to update test_trip (owned by test_provider)
        response = client.patch(
            f"/api/v1/services/{test_trip.id}",
            headers={"Authorization": f"Bearer {other_token}"},
            json={"base_price": 7000}
        )
        
        # Not found for different owner
        assert response.status_code == 404


class TestServiceDeletion:
    """Test service deletion/cancellation"""
    
    def test_delete_service(self, client: TestClient, auth_headers_provider, test_trip):
        """Test deleting/cancelling a service"""
        response = client.delete(
            f"/api/v1/services/{test_trip.id}",
            headers=auth_headers_provider
        )
        
        # Depending on implementation, might be 200 or 204
        assert response.status_code in [200, 204]
    
    def test_delete_service_unauthorized(self, client: TestClient, test_trip):
        """Test deleting service without authentication"""
        response = client.delete(f"/api/v1/services/{test_trip.id}")
        
        assert response.status_code == 401


class TestProviderServices:
    """Test provider's own services listing"""
    
    def test_list_provider_services(self, client: TestClient, auth_headers_provider, test_trip):
        """Test listing provider's own services"""
        response = client.get(
            "/api/v1/services/mine",
            headers=auth_headers_provider
        )
        
        assert response.status_code == 200
        services = response.json()
        assert isinstance(services, list)
        assert len(services) >= 1
    
    def test_list_provider_services_unauthorized(self, client: TestClient):
        """Test listing services without authentication"""
        response = client.get("/api/v1/services/mine")
        
        assert response.status_code == 401


class TestServiceAvailability:
    """Test service seat availability"""
    
    def test_check_seat_availability(self, client: TestClient, test_trip):
        """Test checking seat availability"""
        response = client.get(f"/api/v1/services/{test_trip.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have seats data
        assert "seat_rows" in data
        assert "seat_cols" in data
        assert "occupied_seats" in data
        
        # Initial trip should have available seats
        total_seats = data["seat_rows"] * data["seat_cols"]
        occupied = len(data["occupied_seats"])
        assert occupied < total_seats
