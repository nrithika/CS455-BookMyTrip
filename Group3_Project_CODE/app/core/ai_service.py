import os
from typing import Any, Iterable

from ..core.config import settings
import logging

logger = logging.getLogger("app.ai")

try:
    from groq import Groq  # type: ignore
except Exception:  # pragma: no cover - optional dependency resolution
    Groq = None  # type: ignore

try:
    # Tavily client for web search/citation enrichment
    from tavily import TavilyClient  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    TavilyClient = None  # type: ignore


def _get_groq_client():
    api_key = settings.groq_api_key or os.environ.get("GROQ_API_KEY")
    if not api_key:
        logger.warning("GROQ_API_KEY missing; using fallback responses")
        return None
    if Groq is None:
        logger.warning("groq SDK missing; using fallback responses")
        return None
    try:
        client = Groq(api_key=api_key)
        logger.debug("Groq client initialized")
        return client
    except Exception as e:
        logger.exception("Groq init failed: %s", e)
        return None


def _get_tavily_client():
    """Create a Tavily client if configured; otherwise return None."""
    api_key = (settings.tavily_api_key or os.environ.get("TAVILY_API_KEY")
               or os.environ.get("TAVILY_API_TOKEN"))
    if not api_key:
        logger.info("Tavily key not set; citations disabled")
        return None
    if TavilyClient is None:
        logger.info("tavily client not installed; citations disabled")
        return None
    try:
        client = TavilyClient(api_key=api_key)
        logger.debug("Tavily client initialized")
        return client
    except Exception as e:
        logger.exception("Tavily init failed: %s", e)
        return None


def ai_support_response(user_question: str, context_blurbs: Iterable[str] | None = None) -> str:
    logger.info("ai_support_response: question_len=%d", len(user_question or ""))
    client = _get_groq_client()
    system_prompt = (
        "You are a helpful travel booking assistant. Be concise. "
        "Use the provided context when relevant. If unsure, answer generally."
    )
    context_text = "\n\n".join(list(context_blurbs or []))
    user_content = (
        f"Context:\n{context_text}\n\nQuestion: {user_question}" if context_text else user_question
    )
    # If Tavily is configured, enrich with 1-3 authoritative web citations
    citations: list[str] = []
    tavily = _get_tavily_client()
    if tavily and ("refund" in user_question.lower() or "policy" in user_question.lower() or "baggage" in user_question.lower() or "cancellation" in user_question.lower()):
        try:
            logger.debug("Tavily search running")
            res = tavily.search(query=user_question)
            # res is typically a dict with 'results' array [{"url": ..., "title": ..., "content": ...}, ...]
            items = []
            if isinstance(res, dict):
                items = res.get("results") or res.get("data") or []
            elif isinstance(res, list):
                items = res
            for it in items[:3]:
                url = (it.get("url") if isinstance(it, dict) else None) or ""
                title = (it.get("title") if isinstance(it, dict) else None) or url
                if url:
                    citations.append(f"- {title} ({url})")
        except Exception as e:
            logger.exception("Tavily search failed: %s", e)
    if not client:
        # Fallback deterministic answer if AI is not configured
        base = (
            "Our support is here to help. For bookings, payments, or trip details, "
            "please provide your booking reference and question."
        )
        if citations:
            base += "\n\nReferences:\n" + "\n".join(citations)
        logger.warning("ai_support_response: using fallback (Groq unavailable)")
        return base
    try:
        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": (user_content + ("\n\nCitations (if any):\n" + "\n".join(citations) if citations else ""))},
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.3,
            max_tokens=300,
        )
        answer = chat_completion.choices[0].message.content or ""
        if citations:
            answer += "\n\nReferences:\n" + "\n".join(citations)
        logger.info("ai_support_response: generated answer; len=%d", len(answer))
        return answer
    except Exception as e:
        logger.exception("Groq generation failed: %s", e)
        return (
            "I could not generate an answer right now. Please try again or contact live support."
        )


def rerank_recommendations_with_ai(candidates: list[dict[str, Any]], user_summary: str) -> list[dict[str, Any]]:
    client = _get_groq_client()
    if not client:
        # Heuristic fallback: already ranked by score descending
        return sorted(candidates, key=lambda x: float(x.get("score", 0.0)), reverse=True)

    try:
        description = "\n".join(
            [
                f"[{idx}] {c.get('origin')}->{c.get('destination')} {c.get('mode')} depart={c.get('depart_at')} score={c.get('score', 0)}"
                for idx, c in enumerate(candidates)
            ]
        )
        prompt = (
            "User profile summary:\n" + user_summary + "\n\n"
            "Trips to rank (higher is better for user):\n" + description + "\n\n"
            "Return the best 5 indexes in descending order as a comma-separated list (e.g., 3,1,0,2,4)."
        )
        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You rank travel options for relevance."},
                {"role": "user", "content": prompt},
            ],
            model="llama-3.3-70b-versatile",
            temperature=0,
            max_tokens=64,
        )
        txt = (chat_completion.choices[0].message.content or "").strip()
        order: list[int] = []
        for part in txt.replace("\n", ",").split(","):
            p = part.strip()
            if p.isdigit():
                i = int(p)
                if 0 <= i < len(candidates):
                    order.append(i)
        seen: set[int] = set()
        ordered = [candidates[i] for i in order if not (i in seen or seen.add(i))]
        # Fill remaining
        for i in range(len(candidates)):
            if i not in seen:
                ordered.append(candidates[i])
        return ordered[:5]
    except Exception:
        return sorted(candidates, key=lambda x: float(x.get("score", 0.0)), reverse=True)[:5]


def ai_fraud_assess(features: dict[str, Any]) -> dict[str, Any]:
    """Return a fraud risk assessment.
    Output: { risk_score: float 0..1, reasons: list[str], severity: str }
    """
    # Simple heuristic baseline
    score = 0.0
    reasons: list[str] = []
    if features.get("many_seats", False):
        score += 0.2; reasons.append("Multiple seats in one booking")
    if features.get("last_minute", False):
        score += 0.2; reasons.append("Last-minute payment")
    if features.get("high_amount", False):
        score += 0.2; reasons.append("High transaction amount")
    if features.get("email_domain_suspicious", False):
        score += 0.2; reasons.append("Suspicious email domain")

    client = _get_groq_client()
    if not client:
        severity = "low" if score < 0.4 else ("medium" if score < 0.7 else "high")
        return {"risk_score": min(score, 1.0), "reasons": reasons, "severity": severity}
    try:
        prompt = (
            "Assess if the transaction is fraudulent. Return JSON keys: risk_score (0..1), reasons (array of strings).\n"
            f"Features: {features}"
        )
        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You are a fraud risk expert. Be conservative."},
                {"role": "user", "content": prompt},
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.1,
            max_tokens=200,
            response_format={"type": "json_object"},
        )
        import json

        data = json.loads(chat_completion.choices[0].message.content or "{}")
        risk_score = float(data.get("risk_score", score))
        ai_reasons = data.get("reasons") or []
        if isinstance(ai_reasons, list):
            reasons.extend([str(r) for r in ai_reasons])
        severity = "low" if risk_score < 0.4 else ("medium" if risk_score < 0.7 else "high")
        return {"risk_score": max(0.0, min(risk_score, 1.0)), "reasons": reasons, "severity": severity}
    except Exception:
        severity = "low" if score < 0.4 else ("medium" if score < 0.7 else "high")
        return {"risk_score": min(score, 1.0), "reasons": reasons, "severity": severity}


