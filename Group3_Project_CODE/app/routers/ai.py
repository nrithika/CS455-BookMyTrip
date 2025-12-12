from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..deps import current_customer, current_provider
from ..db import get_db
from ..models import Booking, Trip, Payment, Notification
from ..schemas import (
    AIRecommendationsResponse,
    AIRecommendationItem,
    AISupportRequest,
    AISupportResponse,
    AIFraudAlert,
    AIChatRequest,
    AIChatResponse,
    AIChatMessage,
    ChatSessionCreate,
    ChatSessionRead,
    ChatMessageRead,
)
from ..crud import (
    list_chat_sessions,
    create_chat_session,
    get_chat_session,
    add_chat_message,
    list_chat_messages,
    search_trips_with_stops,
)
from ..core.ai_service import ai_support_response, rerank_recommendations_with_ai, ai_fraud_assess, _get_groq_client
try:
    from ..core.ai_service import _get_tavily_client
except Exception:  # pragma: no cover
    _get_tavily_client = lambda: None  # type: ignore


router = APIRouter(prefix="/api/v1/ai", tags=["ai"])
import logging
logger = logging.getLogger("app.ai")


@router.get("/recommendations", response_model=AIRecommendationsResponse)
def get_recommendations(me = Depends(current_customer), db: Session = Depends(get_db)):
    # Basic candidate pool: upcoming active trips
    trips = db.query(Trip).filter(Trip.status == "active").all()
    # Simple feature for candidate score: closer origin/destination match to prior bookings
    my_bookings = db.query(Booking).filter(Booking.customer_id == me.id).all()
    favored_od: set[tuple[str, str]] = set()
    for b in my_bookings:
        t = db.query(Trip).filter(Trip.id == b.trip_id).first()
        if t:
            favored_od.add((t.origin, t.destination))

    candidates: list[dict] = []
    for t in trips:
        base = 0.5
        if (t.origin, t.destination) in favored_od:
            base += 0.3
        candidates.append({
            "trip_id": str(t.id),
            "mode": t.mode,
            "origin": t.origin,
            "destination": t.destination,
            "depart_at": t.depart_at.isoformat() if hasattr(t.depart_at, 'isoformat') else t.depart_at,
            "arrive_at": t.arrive_at.isoformat() if hasattr(t.arrive_at, 'isoformat') else t.arrive_at,
            "score": base,
        })

    user_summary = f"Customer {me.email}. Preferred routes: {', '.join([f'{o}->{d}' for o,d in favored_od]) or 'none'}"
    ordered = rerank_recommendations_with_ai(candidates, user_summary)
    # Attach a simple rationale placeholder; could be upgraded by LLM later
    items = [AIRecommendationItem(
        trip_id=c["trip_id"],
        mode=c["mode"],
        origin=c["origin"],
        destination=c["destination"],
        depart_at=c["depart_at"],
        arrive_at=c.get("arrive_at"),
        score=float(c.get("score", 0.0)),
        rationale=(f"Matches your route preference {c['origin']}→{c['destination']}" if (c["origin"], c["destination"]) in favored_od else None),
    ) for c in ordered[:5]]
    return {"items": items}


@router.get("/recommendations/search", response_model=AIRecommendationsResponse)
def get_search_recommendations(
    source: str = Query(..., min_length=1),
    destination: str = Query(..., min_length=1),
    travel_date: str = Query(..., description="ISO date, e.g. 2025-10-12"),
    optimize: str = Query("balanced", regex="^(balanced|cost|time|popularity)$"),
    me = Depends(current_customer),
    db: Session = Depends(get_db),
):
    """Personalized recommendations for a specific search.

    Optimizes for cost, time, or popularity using a mixed heuristic and optional LLM reranking.
    Precondition: user is logged in; inputs come from search form.
    """
    from datetime import datetime
    from ..pricing import compute_dynamic_price
    try:
        # Accept YYYY-MM-DD or full ISO datetime
        if len(travel_date) <= 10:
            dt = datetime.fromisoformat(travel_date)
        else:
            dt = datetime.fromisoformat(travel_date)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid travel_date; expected YYYY-MM-DD")

    # Build candidate pool from search results
    trips = list(search_trips_with_stops(db, source=source.strip(), destination=destination.strip(), travel_date=dt))
    if not trips:
        return {"items": []}

    # User route preferences from history
    my_bookings = db.query(Booking).filter(Booking.customer_id == me.id).all()
    favored_od: set[tuple[str, str]] = set()
    for b in my_bookings:
        t = db.query(Trip).filter(Trip.id == b.trip_id).first()
        if t:
            favored_od.add((t.origin, t.destination))

    # Collect features for normalization
    prices: list[int] = []
    durations: list[float] = []
    pops: list[int] = []
    features: list[tuple[Trip, int, float, int]] = []  # (trip, price, duration_hours, popularity_count)
    for t in trips:
        price = int(compute_dynamic_price(db, t))
        try:
            duration_hours = max((t.arrive_at - t.depart_at).total_seconds() / 3600.0, 0.0)
        except Exception:
            duration_hours = 0.0
        pop = (
            db.query(Booking)
            .filter(Booking.trip_id == t.id, Booking.state == "confirmed")
            .count()
        )
        prices.append(price)
        durations.append(duration_hours)
        pops.append(pop)
        features.append((t, price, duration_hours, pop))

    # Avoid zero-division in normalization
    p_min, p_max = min(prices), max(prices)
    d_min, d_max = min(durations), max(durations)
    pop_min, pop_max = min(pops), max(pops)

    def norm(val: float, lo: float, hi: float) -> float:
        if hi <= lo:
            return 0.0
        return (val - lo) / (hi - lo)

    # Weights based on optimize mode
    if optimize == "cost":
        w_cost, w_time, w_pop = 0.6, 0.2, 0.2
    elif optimize == "time":
        w_cost, w_time, w_pop = 0.2, 0.6, 0.2
    elif optimize == "popularity":
        w_cost, w_time, w_pop = 0.2, 0.2, 0.6
    else:
        w_cost, w_time, w_pop = 0.34, 0.33, 0.33

    candidates: list[dict] = []
    for t, price, dur_h, pop in features:
        # Lower price and time are better, higher popularity is better
        price_score = 1.0 - norm(float(price), float(p_min), float(p_max)) if p_max > 0 else 0.0
        time_score = 1.0 - norm(float(dur_h), float(d_min), float(d_max)) if d_max > 0 else 0.0
        pop_score = norm(float(pop), float(pop_min), float(pop_max)) if pop_max > 0 else 0.0
        base = w_cost * price_score + w_time * time_score + w_pop * pop_score
        if (t.origin, t.destination) in favored_od:
            base += 0.1

        tags: list[str] = []
        if price <= (p_min + (p_max - p_min) * 0.2 if p_max > p_min else price):
            tags.append("Cheaper")
        if dur_h <= (d_min + (d_max - d_min) * 0.2 if d_max > d_min else dur_h):
            tags.append("Faster")
        if pop >= (pop_min + (pop_max - pop_min) * 0.8 if pop_max > pop_min else pop):
            tags.append("Popular")
        if (t.origin, t.destination) in favored_od:
            tags.append("Matches your past routes")

        candidates.append({
            "trip_id": str(t.id),
            "mode": t.mode,
            "origin": t.origin,
            "destination": t.destination,
            "depart_at": t.depart_at.isoformat() if hasattr(t.depart_at, 'isoformat') else t.depart_at,
            "arrive_at": t.arrive_at.isoformat() if hasattr(t.arrive_at, 'isoformat') else t.arrive_at,
            "score": float(max(0.0, min(base, 1.0))),
            "_rationale": ", ".join(tags) if tags else None,
        })

    user_summary = (
        f"Search: {source}->{destination} on {travel_date}. Optimize: {optimize}. "
        f"Preferred routes: {', '.join([f'{o}->{d}' for o,d in favored_od]) or 'none'}."
    )
    ordered = rerank_recommendations_with_ai(candidates, user_summary)
    items = [AIRecommendationItem(
        trip_id=c["trip_id"],
        mode=c["mode"],
        origin=c["origin"],
        destination=c["destination"],
        depart_at=c["depart_at"],
        arrive_at=c.get("arrive_at"),
        score=float(c.get("score", 0.0)),
        rationale=(c.get("_rationale") or None),
    ) for c in ordered[:5]]
    return {"items": items}


@router.post("/support", response_model=AISupportResponse)
def support_chat(payload: AISupportRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    # Build lightweight context from recent bookings
    recents = db.query(Booking).filter(Booking.customer_id == me.id).order_by(Booking.created_at.desc()).limit(5).all()
    blurbs: list[str] = []
    for b in recents:
        t = db.query(Trip).filter(Trip.id == b.trip_id).first()
        if not t:
            continue
        blurbs.append(f"Booking {b.ref}: {t.origin}->{t.destination} depart {t.depart_at} state={b.state} amount={b.total_amount}")
    logger.info("/support called by %s", me.email)
    answer = ai_support_response(payload.message, blurbs)
    return {"response": answer}


@router.get("/fraud-alerts", response_model=list[AIFraudAlert])
def provider_fraud_alerts(me = Depends(current_provider), db: Session = Depends(get_db)):
    notifs = db.query(Notification).filter(Notification.provider_id == me.id, Notification.type == "fraud_alert").order_by(Notification.id.desc()).limit(20).all()
    out: list[AIFraudAlert] = []
    for n in notifs:
        out.append(AIFraudAlert(
            id=n.id,
            booking_ref=n.meta.get("booking_ref") if isinstance(n.meta, dict) else None,
            severity=n.meta.get("severity") if isinstance(n.meta, dict) else "low",
            title=n.title,
            body=n.body,
            created_at=n.sent_at,
        ))
    return out


# Deprecated in-memory store replaced by DB-backed sessions/messages


@router.post("/chat", response_model=AIChatResponse)
def ai_chat(payload: AIChatRequest, me = Depends(current_customer), db: Session = Depends(get_db)):
    import uuid
    logger.info("/chat called by %s; use_web=%s", me.email, payload.use_web)
    # Ensure session
    session = None
    if payload.session_id:
        session = get_chat_session(db, session_id=payload.session_id, customer_id=me.id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    else:
        # derive simple title from first message
        title = payload.message.strip().split("\n", 1)[0][:80]
        session = create_chat_session(db, customer_id=me.id, title=title)

    # Build context from last messages
    prev_msgs = list_chat_messages(db, session_id=session.id, customer_id=me.id, limit=20)
    context_blurbs = [m.content for m in prev_msgs[-10:] if m.role == "assistant"]
    assistant_reply = ai_support_response(payload.message, context_blurbs)

    # Persist both user message and assistant reply
    add_chat_message(db, session=session, customer_id=me.id, role="user", content=payload.message)
    add_chat_message(db, session=session, customer_id=me.id, role="assistant", content=assistant_reply)

    # Return last 50 messages as simplified AIChatMessage objects
    msgs = list_chat_messages(db, session_id=session.id, customer_id=me.id, limit=50)
    out = [AIChatMessage(id=str(m.id), role=m.role, content=m.content, citations=m.citations if isinstance(m.citations, list) else None) for m in msgs]
    return AIChatResponse(session_id=str(session.id), messages=out)


@router.get("/chat/sessions", response_model=list[ChatSessionRead])
def get_chat_sessions(me = Depends(current_customer), db: Session = Depends(get_db), limit: int = Query(50, ge=1, le=200)):
    sessions = list_chat_sessions(db, customer_id=me.id, limit=limit)
    return sessions


@router.post("/chat/sessions", response_model=ChatSessionRead)
def create_session(payload: ChatSessionCreate, me = Depends(current_customer), db: Session = Depends(get_db)):
    sess = create_chat_session(db, customer_id=me.id, title=payload.title)
    return sess


@router.get("/chat/sessions/{session_id}/messages", response_model=list[ChatMessageRead])
def get_session_messages(session_id: str, me = Depends(current_customer), db: Session = Depends(get_db), limit: int = Query(50, ge=1, le=500)):
    # Validate session ownership
    sess = get_chat_session(db, session_id=session_id, customer_id=me.id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    msgs = list_chat_messages(db, session_id=sess.id, customer_id=me.id, limit=limit)
    return msgs


@router.get("/status")
def ai_status():
    return {
        "groq_ready": bool(_get_groq_client()),
        "tavily_ready": bool(_get_tavily_client()),
    }


# Helper that can be called from other routers (e.g., payment) to record fraud
def record_fraud_notification(db: Session, provider_id, booking_ref: str, assessment: dict):
    severity = assessment.get("severity", "low")
    title = f"Potential fraud ({severity})"
    body = ", ".join(assessment.get("reasons", [])) or "Automatic risk signal detected."
    notif = Notification(
        provider_id=provider_id,
        type="fraud_alert",
        title=title,
        body=body,
        channel="inapp",
        status="sent",
        meta={"booking_ref": booking_ref, "severity": severity, "risk_score": assessment.get("risk_score", 0.0)},
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


