from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError

from .core.security import decode_token
from .db import get_db
from .crud import get_customer_by_id, get_service_provider_by_id


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/customers/login")


def get_current_user_token(token: Annotated[str, Depends(oauth2_scheme)]) -> dict:
    try:
        payload = decode_token(token)
        return payload
    except (ValueError, JWTError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")


def require_roles(*allowed_roles: str):
    def dependency(payload: Annotated[dict, Depends(get_current_user_token)]) -> dict:
        role = payload.get("role")
        if allowed_roles and role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough privileges")
        return payload

    return dependency


def current_customer(payload: Annotated[dict, Depends(require_roles("customer"))], db=Depends(get_db)):
    sub = payload.get("sub", "")
    if not isinstance(sub, str) or not sub.startswith("customer:"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid subject")
    customer_id = sub.split(":", 1)[1]
    customer = get_customer_by_id(db, customer_id)
    if not customer or not customer.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or missing account")
    return customer


def current_provider(payload: Annotated[dict, Depends(require_roles("provider"))], db=Depends(get_db)):
    sub = payload.get("sub", "")
    if not isinstance(sub, str) or not sub.startswith("provider:"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid subject")
    provider_id = sub.split(":", 1)[1]
    provider = get_service_provider_by_id(db, provider_id)
    if not provider or not provider.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or missing account")
    return provider

