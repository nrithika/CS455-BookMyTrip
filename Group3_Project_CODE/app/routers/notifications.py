from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..deps import current_customer, current_provider
from ..db import get_db
from ..models import Notification


router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("/customer")
def list_customer_notifications(me = Depends(current_customer), db: Session = Depends(get_db)):
    items = db.query(Notification).filter(Notification.customer_id == me.id).order_by(Notification.id.desc()).all()
    return [
        {
            "id": n.id,
            "type": n.type,
            "title": n.title,
            "body": n.body,
            "channel": n.channel,
            "sent_at": n.sent_at,
            "status": n.status,
        } for n in items
    ]


@router.get("/provider")
def list_provider_notifications(me = Depends(current_provider), db: Session = Depends(get_db)):
    items = db.query(Notification).filter(Notification.provider_id == me.id).order_by(Notification.id.desc()).all()
    return [
        {
            "id": n.id,
            "type": n.type,
            "title": n.title,
            "body": n.body,
            "channel": n.channel,
            "sent_at": n.sent_at,
            "status": n.status,
        } for n in items
    ]

