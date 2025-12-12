from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..db import get_db
from ..deps import current_provider
from ..crud import get_service_provider_by_id, update_service_provider_profile


router = APIRouter(prefix="/api/v1/providers", tags=["providers"])


@router.get("/profile", response_model=schemas.ServiceProviderProfileRead)
def get_provider_profile(me = Depends(current_provider), db: Session = Depends(get_db)):
    """Get the current provider's profile details."""
    return me


@router.patch("/profile", response_model=schemas.ServiceProviderProfileRead)
def update_provider_profile(
    payload: schemas.ServiceProviderProfileUpdate,
    me = Depends(current_provider),
    db: Session = Depends(get_db),
):
    """Update the current provider's profile details."""
    update_data = payload.model_dump(exclude_none=True)
    updated = update_service_provider_profile(db, me.id, profile_data=update_data)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    return updated


@router.get("/{provider_id:uuid}/profile", response_model=schemas.ServiceProviderProfileRead)
def get_provider_profile_by_id(provider_id: str, db: Session = Depends(get_db)):
    """Get provider profile details by ID (public endpoint for displaying provider info)."""
    provider = get_service_provider_by_id(db, provider_id)
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    return provider

