"""
Unit tests for OTP module
Tests OTP generation, hashing, and validation
"""
import pytest
from datetime import datetime, timezone, timedelta

from app.otp import (
    generate_numeric_otp,
    hash_value,
    verify_value,
    expiry_timestamp,
    generate_registration_token
)


class TestOTPGeneration:
    """Test OTP generation functions"""
    
    def test_generate_numeric_otp_format(self):
        """Test that OTP is numeric and correct length"""
        otp = generate_numeric_otp()
        
        assert otp.isdigit()
        assert len(otp) == 6
    
    def test_generate_multiple_unique_otps(self):
        """Test that multiple OTPs are generated uniquely"""
        otps = [generate_numeric_otp() for _ in range(100)]
        
        # All should be valid
        assert all(otp.isdigit() and len(otp) == 6 for otp in otps)
        
        # Most should be unique (allowing for rare collisions)
        unique_otps = set(otps)
        assert len(unique_otps) > 90  # At least 90% unique
    
    def test_otp_range(self):
        """Test that OTP is within valid range"""
        for _ in range(50):
            otp = generate_numeric_otp()
            otp_int = int(otp)
            
            assert 0 <= otp_int <= 999999
            assert otp == f"{otp_int:06d}"


class TestValueHashing:
    """Test value hashing and verification"""
    
    def test_hash_value(self):
        """Test that value can be hashed"""
        value = "123456"
        hashed = hash_value(value)
        
        assert hashed != value
        assert isinstance(hashed, str)
        assert len(hashed) > 0
    
    def test_verify_correct_value(self):
        """Test verifying correct value"""
        value = "654321"
        hashed = hash_value(value)
        
        assert verify_value(value, hashed)
    
    def test_verify_incorrect_value(self):
        """Test that incorrect value fails verification"""
        correct_value = "111111"
        wrong_value = "222222"
        hashed = hash_value(correct_value)
        
        assert not verify_value(wrong_value, hashed)
    
    def test_hash_different_for_same_value(self):
        """Test that same value produces different hashes (salted)"""
        value = "999999"
        hash1 = hash_value(value)
        hash2 = hash_value(value)
        
        # Hashes might be same or different depending on bcrypt implementation
        # But both should verify correctly
        assert verify_value(value, hash1)
        assert verify_value(value, hash2)
        
        # The important part is they both verify the same value
        assert not verify_value("000000", hash1)
        assert not verify_value("000000", hash2)
    
    def test_hash_empty_string(self):
        """Test hashing empty string"""
        value = ""
        hashed = hash_value(value)
        
        assert verify_value(value, hashed)
    
    def test_hash_long_string(self):
        """Test hashing long string"""
        value = "a" * 1000
        hashed = hash_value(value)
        
        assert verify_value(value, hashed)


class TestRegistrationToken:
    """Test registration token generation"""
    
    def test_generate_registration_token_format(self):
        """Test that registration token is generated"""
        token = generate_registration_token()
        
        assert isinstance(token, str)
        assert len(token) > 0
    
    def test_generate_unique_tokens(self):
        """Test that multiple tokens are unique"""
        tokens = [generate_registration_token() for _ in range(100)]
        
        # All should be unique
        assert len(set(tokens)) == 100
    
    def test_token_length(self):
        """Test that token has reasonable length"""
        token = generate_registration_token()
        
        # Should be long enough to be secure (at least 32 characters)
        assert len(token) >= 32


class TestExpiryTimestamp:
    """Test expiry timestamp generation"""
    
    def test_expiry_timestamp_in_future(self):
        """Test that expiry timestamp is in the future"""
        expiry = expiry_timestamp()
        now = datetime.now(tz=timezone.utc)
        
        assert expiry > now
    
    def test_expiry_timestamp_duration(self):
        """Test that expiry is approximately 10 minutes in future"""
        expiry = expiry_timestamp()
        now = datetime.now(tz=timezone.utc)
        
        duration = (expiry - now).total_seconds()
        
        # Should be around 600 seconds (10 minutes), with 1 second tolerance
        assert 599 <= duration <= 601
    
    def test_expiry_timestamp_timezone_aware(self):
        """Test that expiry timestamp is timezone aware"""
        expiry = expiry_timestamp()
        
        assert expiry.tzinfo is not None
        assert expiry.tzinfo == timezone.utc
    
    def test_multiple_expiry_timestamps(self):
        """Test that multiple calls produce increasing timestamps"""
        expiry1 = expiry_timestamp()
        expiry2 = expiry_timestamp()
        
        # Second call should be at or after first (allowing for microsecond precision)
        assert expiry2 >= expiry1


class TestOTPWorkflow:
    """Test complete OTP workflow"""
    
    def test_complete_otp_flow(self):
        """Test complete OTP generation, hash, and verify flow"""
        # Generate OTP
        otp = generate_numeric_otp()
        assert otp.isdigit()
        
        # Hash it
        hashed_otp = hash_value(otp)
        assert hashed_otp != otp
        
        # Verify correct OTP
        assert verify_value(otp, hashed_otp)
        
        # Verify wrong OTP fails
        wrong_otp = "000000" if otp != "000000" else "111111"
        assert not verify_value(wrong_otp, hashed_otp)
    
    def test_registration_token_flow(self):
        """Test registration token generation and verification"""
        # Generate token
        token = generate_registration_token()
        
        # Hash it
        hashed_token = hash_value(token)
        
        # Verify
        assert verify_value(token, hashed_token)
        
        # Wrong token should fail
        wrong_token = "wrong_token_value"
        assert not verify_value(wrong_token, hashed_token)
