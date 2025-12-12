"""
Integration tests for authentication API endpoints
Tests customer and provider registration/login flows
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch, MagicMock

from app.models import Customer, ServiceProvider


class TestCustomerRegistration:
    """Test customer registration flow"""
    
    @patch('app.routers.auth.send_email')
    def test_customer_register_start(self, mock_send_email, client: TestClient, db: Session):
        """Test starting customer registration"""
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": "newcustomer@example.com"}
        )
        
        assert response.status_code == 200
        assert response.json()["message"] == "OTP sent to email"
        assert mock_send_email.called
    
    @patch('app.routers.auth.send_email')
    def test_customer_register_duplicate_email(self, mock_send_email, client: TestClient, test_customer):
        """Test registration with duplicate email"""
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": test_customer.email}
        )
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]
    
    @patch('app.routers.auth.send_email')
    def test_customer_complete_registration_flow(self, mock_send_email, client: TestClient, db: Session):
        """Test complete customer registration flow"""
        email = "complete.flow@example.com"
        
        # Step 1: Start registration
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": email}
        )
        assert response.status_code == 200
        
        # Extract OTP from mock call
        mock_send_email.assert_called_once()
        email_body = mock_send_email.call_args[0][2]
        otp = email_body.split("OTP is: ")[1].split(".")[0]
        
        # Step 2: Verify OTP
        response = client.post(
            "/api/v1/auth/customers/register/verify",
            json={"email": email, "otp": otp}
        )
        assert response.status_code == 200
        registration_token = response.json()["registration_token"]
        
        # Step 3: Set password
        response = client.post(
            "/api/v1/auth/customers/register/set-password",
            json={
                "email": email,
                "registration_token": registration_token,
                "password": "SecurePassword123"
            }
        )
        assert response.status_code == 201
        customer_data = response.json()
        assert customer_data["email"] == email
        assert customer_data["is_active"] is True
    
    def test_customer_verify_invalid_otp(self, client: TestClient):
        """Test OTP verification with invalid OTP"""
        response = client.post(
            "/api/v1/auth/customers/register/verify",
            json={"email": "test@example.com", "otp": "999999"}
        )
        
        assert response.status_code == 400
        assert "not found" in response.json()["detail"].lower()


class TestCustomerLogin:
    """Test customer login"""
    
    def test_customer_login_success(self, client: TestClient, test_customer):
        """Test successful customer login"""
        response = client.post(
            "/api/v1/auth/customers/login",
            data={
                "username": "test.customer@example.com",
                "password": "TestPassword123"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_customer_login_wrong_password(self, client: TestClient, test_customer):
        """Test login with wrong password"""
        response = client.post(
            "/api/v1/auth/customers/login",
            data={
                "username": "test.customer@example.com",
                "password": "WrongPassword123"
            }
        )
        
        assert response.status_code == 400
        assert "Incorrect" in response.json()["detail"]
    
    def test_customer_login_nonexistent_email(self, client: TestClient):
        """Test login with non-existent email"""
        response = client.post(
            "/api/v1/auth/customers/login",
            data={
                "username": "nonexistent@example.com",
                "password": "SomePassword123"
            }
        )
        
        assert response.status_code == 400
        assert "Incorrect" in response.json()["detail"]
    
    def test_customer_login_inactive_account(self, client: TestClient, db: Session, test_customer):
        """Test login with inactive account"""
        # Deactivate customer
        test_customer.is_active = False
        db.commit()
        
        response = client.post(
            "/api/v1/auth/customers/login",
            data={
                "username": "test.customer@example.com",
                "password": "TestPassword123"
            }
        )
        
        assert response.status_code == 400


class TestProviderRegistration:
    """Test provider registration flow"""
    
    @patch('app.routers.auth.send_email')
    def test_provider_register_start(self, mock_send_email, client: TestClient, db: Session):
        """Test starting provider registration"""
        response = client.post(
            "/api/v1/auth/providers/register/start",
            json={"email": "newprovider@example.com"}
        )
        
        assert response.status_code == 200
        assert response.json()["message"] == "OTP sent to email"
        assert mock_send_email.called
    
    @patch('app.routers.auth.send_email')
    def test_provider_register_duplicate_email(self, mock_send_email, client: TestClient, test_provider):
        """Test provider registration with duplicate email"""
        response = client.post(
            "/api/v1/auth/providers/register/start",
            json={"email": test_provider.email}
        )
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]


class TestProviderLogin:
    """Test provider login"""
    
    def test_provider_login_success(self, client: TestClient, test_provider):
        """Test successful provider login"""
        response = client.post(
            "/api/v1/auth/providers/login",
            data={
                "username": "test.provider@example.com",
                "password": "TestPassword123"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_provider_login_wrong_password(self, client: TestClient, test_provider):
        """Test provider login with wrong password"""
        response = client.post(
            "/api/v1/auth/providers/login",
            data={
                "username": "test.provider@example.com",
                "password": "WrongPassword123"
            }
        )
        
        assert response.status_code == 400


class TestAccountDeactivation:
    """Test account deactivation"""
    
    def test_customer_deactivate(self, client: TestClient, auth_headers_customer, db: Session, test_customer):
        """Test customer account deactivation"""
        response = client.post(
            "/api/v1/auth/customers/deactivate",
            headers=auth_headers_customer
        )
        
        assert response.status_code == 200
        assert "deactivated" in response.json()["message"]
        
        # Verify customer is deactivated
        db.refresh(test_customer)
        assert test_customer.is_active is False
    
    def test_provider_deactivate(self, client: TestClient, auth_headers_provider, db: Session, test_provider):
        """Test provider account deactivation"""
        response = client.post(
            "/api/v1/auth/providers/deactivate",
            headers=auth_headers_provider
        )
        
        assert response.status_code == 200
        assert "deactivated" in response.json()["message"]
        
        # Verify provider is deactivated
        db.refresh(test_provider)
        assert test_provider.is_active is False


class TestCrossActorValidation:
    """Test that customers and providers are kept separate"""
    
    @patch('app.routers.auth.send_email')
    def test_cannot_register_customer_with_provider_email(self, mock_send_email, client: TestClient, test_provider):
        """Test that customer cannot use provider's email"""
        response = client.post(
            "/api/v1/auth/customers/register/start",
            json={"email": test_provider.email}
        )
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]
    
    @patch('app.routers.auth.send_email')
    def test_cannot_register_provider_with_customer_email(self, mock_send_email, client: TestClient, test_customer):
        """Test that provider cannot use customer's email"""
        response = client.post(
            "/api/v1/auth/providers/register/start",
            json={"email": test_customer.email}
        )
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]
