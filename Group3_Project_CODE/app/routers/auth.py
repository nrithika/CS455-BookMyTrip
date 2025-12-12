from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from .. import schemas
from ..core.security import create_access_token, get_password_hash, verify_password
from ..crud import (
    create_customer,
    get_customer_by_email,
    create_service_provider,
    get_service_provider_by_email,
    create_registration_otp,
    get_latest_registration_otp,
    mark_registration_otp_consumed,
    set_registration_token,
    delete_service_provider,
)
from ..db import get_db
from ..deps import current_customer, current_provider
from ..core.email_service import send_email
from ..otp import generate_numeric_otp, hash_value, verify_value, expiry_timestamp, generate_registration_token



router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


# Removed generic user register/login


# Customer auth
@router.post("/customers/register/start")
def register_customer_start(req: schemas.OTPStartRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    # Disallow duplicates across both actors
    if get_customer_by_email(db, email) or get_service_provider_by_email(db, email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    otp_plain = generate_numeric_otp()
    otp_hashed = hash_value(otp_plain)
    exp = expiry_timestamp()
    create_registration_otp(db, email=email, actor="customer", hashed_otp=otp_hashed, expires_at=exp)
    send_email("Your verification code", email, f"Your OTP is: {otp_plain}. It expires in 10 minutes.")
    return {"message": "OTP sent to email"}


@router.post("/customers/register/verify", response_model=schemas.RegistrationTokenResponse)
def register_customer_verify(req: schemas.OTPVerifyRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    otp_val = req.otp.strip()
    otp_row = get_latest_registration_otp(db, email=email, actor="customer")
    if not otp_row or otp_row.consumed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP not found")
    from datetime import datetime, timezone

    if otp_row.expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP expired")
    if not verify_value(otp_val, otp_row.hashed_otp):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OTP")
    token_plain = generate_registration_token()
    token_hashed = hash_value(token_plain)
    token_exp = expiry_timestamp()
    set_registration_token(db, otp_row, token_hashed=token_hashed, token_expires_at=token_exp)
    return {"registration_token": token_plain}


@router.post("/customers/register/set-password", response_model=schemas.CustomerRead, status_code=201)
def register_customer_set_password(req: schemas.SetPasswordRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    reg_token = req.registration_token.strip()
    otp_row = get_latest_registration_otp(db, email=email, actor="customer")
    if not otp_row or otp_row.consumed or not otp_row.verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Registration not verified")
    from datetime import datetime, timezone

    if not otp_row.registration_token_expires_at or otp_row.registration_token_expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Registration token expired")
    if not otp_row.registration_token_hashed or not verify_value(reg_token, otp_row.registration_token_hashed):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid registration token")
    # Final guard against cross-actor duplicates
    if get_service_provider_by_email(db, email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    hashed_pw = get_password_hash(req.password)
    created = create_customer(db, email=email, hashed_password=hashed_pw)
    mark_registration_otp_consumed(db, otp_row)
    return created


@router.post("/customers/login", response_model=schemas.Token)
def login_customer(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    customer = get_customer_by_email(db, form_data.username)
    if not customer or not customer.is_active or not verify_password(form_data.password, customer.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect email or password")
    token = create_access_token(subject=f"customer:{customer.id}", extra={"role": "customer"})
    return {"access_token": token, "token_type": "bearer"}


# Service provider auth
@router.post("/providers/register/start")
def register_provider_start(req: schemas.OTPStartRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    # Disallow duplicates across both actors
    if get_service_provider_by_email(db, email) or get_customer_by_email(db, email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    otp_plain = generate_numeric_otp()
    otp_hashed = hash_value(otp_plain)
    exp = expiry_timestamp()
    create_registration_otp(db, email=email, actor="provider", hashed_otp=otp_hashed, expires_at=exp)
    send_email("Your verification code", email, f"Your OTP is: {otp_plain}. It expires in 10 minutes.")
    return {"message": "OTP sent to email"}


@router.post("/providers/register/verify", response_model=schemas.RegistrationTokenResponse)
def register_provider_verify(req: schemas.OTPVerifyRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    otp_val = req.otp.strip()
    otp_row = get_latest_registration_otp(db, email=email, actor="provider")
    if not otp_row or otp_row.consumed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP not found")
    from datetime import datetime, timezone

    if otp_row.expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP expired")
    if not verify_value(otp_val, otp_row.hashed_otp):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OTP")
    token_plain = generate_registration_token()
    token_hashed = hash_value(token_plain)
    token_exp = expiry_timestamp()
    set_registration_token(db, otp_row, token_hashed=token_hashed, token_expires_at=token_exp)
    return {"registration_token": token_plain}


@router.post("/providers/register/set-password", response_model=schemas.ServiceProviderRead, status_code=201)
def register_provider_set_password(req: schemas.SetPasswordRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    reg_token = req.registration_token.strip()
    otp_row = get_latest_registration_otp(db, email=email, actor="provider")
    if not otp_row or otp_row.consumed or not otp_row.verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Registration not verified")
    from datetime import datetime, timezone

    if not otp_row.registration_token_expires_at or otp_row.registration_token_expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Registration token expired")
    if not otp_row.registration_token_hashed or not verify_value(reg_token, otp_row.registration_token_hashed):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid registration token")
    # Final guard against cross-actor duplicates
    if get_customer_by_email(db, email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    hashed_pw = get_password_hash(req.password)
    created = create_service_provider(db, email=email, hashed_password=hashed_pw)
    mark_registration_otp_consumed(db, otp_row)
    return created


@router.post("/providers/login", response_model=schemas.Token)
def login_service_provider(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    provider = get_service_provider_by_email(db, form_data.username)
    if not provider or not provider.is_active or not verify_password(form_data.password, provider.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect email or password")
    token = create_access_token(subject=f"provider:{provider.id}", extra={"role": "provider"})
    return {"access_token": token, "token_type": "bearer"}
@router.post("/customers/deactivate")
def deactivate_customer(me = Depends(current_customer), db: Session = Depends(get_db)):
    from ..crud import set_customer_active
    set_customer_active(db, me.id, active=False)
    return {"message": "Account deactivated"}


@router.post("/providers/deactivate")
def deactivate_provider(me = Depends(current_provider), db: Session = Depends(get_db)):
    from ..crud import set_service_provider_active
    set_service_provider_active(db, me.id, active=False)
    return {"message": "Account deactivated"}


@router.delete("/providers/delete")
def delete_provider_account(me = Depends(current_provider), db: Session = Depends(get_db)):
    """
    Permanently delete the service provider's account and all related data.
    This action cannot be undone.
    """
    deleted = delete_service_provider(db, me.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    return {"message": "Account permanently deleted"}

