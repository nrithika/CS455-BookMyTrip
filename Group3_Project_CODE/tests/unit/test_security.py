"""
Unit tests for security module
Tests password hashing, JWT token creation/validation
"""
import pytest
from datetime import datetime, timezone, timedelta
from jose import jwt, JWTError

from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    decode_token
)
from app.core.config import settings


class TestPasswordHashing:
    """Test password hashing and verification"""
    
    def test_password_hash_and_verify(self):
        """Test that password can be hashed and verified"""
        password = "MySecurePassword123!"
        hashed = get_password_hash(password)
        
        assert hashed != password
        assert verify_password(password, hashed)
    
    def test_verify_wrong_password(self):
        """Test that wrong password fails verification"""
        password = "CorrectPassword"
        wrong_password = "WrongPassword"
        hashed = get_password_hash(password)
        
        assert not verify_password(wrong_password, hashed)
    
    def test_different_hashes_for_same_password(self):
        """Test that same password produces different hashes (salt)"""
        password = "SamePassword123"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        assert hash1 != hash2
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)


class TestJWTToken:
    """Test JWT token creation and decoding"""
    
    def test_create_access_token(self):
        """Test creating a valid access token"""
        subject = "customer:123e4567-e89b-12d3-a456-426614174000"
        token = create_access_token(subject=subject)
        
        assert token is not None
        assert isinstance(token, str)
        
        # Verify token can be decoded
        payload = decode_token(token)
        assert payload["sub"] == subject
    
    def test_create_token_with_extra_data(self):
        """Test creating token with additional claims"""
        subject = "provider:456e4567-e89b-12d3-a456-426614174001"
        extra = {"role": "provider", "email": "test@example.com"}
        token = create_access_token(subject=subject, extra=extra)
        
        payload = decode_token(token)
        assert payload["sub"] == subject
        assert payload["role"] == "provider"
        assert payload["email"] == "test@example.com"
    
    def test_token_expiration(self):
        """Test that token contains valid expiration"""
        subject = "customer:789"
        expires_minutes = 30
        token = create_access_token(subject=subject, expires_minutes=expires_minutes)
        
        payload = decode_token(token)
        exp_timestamp = payload["exp"]
        
        # Verify expiration is in the future
        now = datetime.now(tz=timezone.utc).timestamp()
        assert exp_timestamp > now
        
        # Verify expiration is approximately correct (within 1 minute tolerance)
        expected_exp = now + (expires_minutes * 60)
        assert abs(exp_timestamp - expected_exp) < 60
    
    def test_decode_invalid_token(self):
        """Test that invalid token raises error"""
        invalid_token = "invalid.token.here"
        
        with pytest.raises(ValueError, match="Invalid token"):
            decode_token(invalid_token)
    
    def test_decode_expired_token(self):
        """Test that expired token raises error"""
        # Create token that expires immediately
        subject = "customer:999"
        token = create_access_token(subject=subject, expires_minutes=-1)
        
        with pytest.raises(ValueError, match="Invalid token"):
            decode_token(token)


class TestTokenSecurity:
    """Test token security features"""
    
    def test_token_signature_verification(self):
        """Test that token signature is verified"""
        subject = "customer:123"
        token = create_access_token(subject=subject)
        
        # Tamper with token
        parts = token.split('.')
        if len(parts) == 3:
            tampered_token = f"{parts[0]}.{parts[1]}.invalidsignature"
            
            with pytest.raises(ValueError, match="Invalid token"):
                decode_token(tampered_token)
    
    def test_token_uses_secret_key(self):
        """Test that tokens are signed with secret key"""
        subject = "customer:456"
        token = create_access_token(subject=subject)
        
        # Try to decode with wrong secret
        with pytest.raises(JWTError):
            jwt.decode(token, "wrong_secret_key", algorithms=["HS256"])
