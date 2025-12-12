## Project Overview

BookYourTrip is a simple multi-tenant travel booking platform. It lets service providers publish scheduled trips (bus/train/flight/ferry), and lets customers search, select seats, and book. It includes OTP-based registration, JWT auth, dynamic pricing, seat locking, waitlists, receipts/exports (CSV/PDF), notifications, and an AI assistant for recommendations and support. The repo ships with a FastAPI backend, a React frontend, and Docker Compose for local dev.

## Tech Stack

- Backend: FastAPI, SQLAlchemy 2.x, Pydantic v2, python-jose (JWT), Passlib (bcrypt)
- Database: PostgreSQL (via `psycopg`), auto table creation on app start
- Frontend: React 18 + Vite, Material UI
- Realtime: Server-Sent Events (SSE) for live trip availability and dynamic price updates
- AI/Automation: Optional Groq LLM (recommendations/chat/fraud heuristics) and Tavily (web citations)
- Notifications: Email via SMTP (dev: logs to console), optional Twilio SMS, optional Firebase (FCM) push
- Packaging/Dev: Dockerfile for backend and frontend; docker-compose for full stack

Why these? FastAPI + SQLAlchemy gives a clean, typed Python backend with good performance. React + Vite keeps the frontend quick to iterate. SSE is trivial to deploy and works well for incremental updates. Optional AI is isolated behind simple adapters so the app still runs without API keys.

## Key Features

- Auth and onboarding
  - OTP-based registration flows (customers and providers)
  - Email delivery for OTP (or console log in dev)
  - JWT bearer auth; role-based access (customer, provider)
- Provider side
  - Create/update/delete trips with seat layout and intermediate stops
  - Dynamic pricing based on occupancy/time-to-departure
  - Provider metrics: active services, bookings, revenue, cancellations
  - Fraud alerts (from payment-time risk scoring)
- Customer side
  - Search by origin/destination/date (supports intermediate stop matching, fuzzy match)
  - Segment booking (e.g., board at stop 2, get off at stop 4)
  - Seat locking during checkout, OTP-confirmed payments (simulated)
  - Dashboard and trip history with CSV/PDF export
  - Waitlist (join, position, auto-promotions)
  - Saved passenger profiles and per-seat passenger editing
  - In-app notifications for booking confirmations, refunds, schedule changes
- Realtime
  - SSE stream for per-trip availability and dynamic price updates
- AI
  - Personalized recommendations and search reranking (optional Groq)
  - Support chat with lightweight context and optional web citations (Tavily)
  - Fraud risk scoring at payment start (heuristics + optional AI)
- Dev tooling
  - Seeding script from `data/trips.csv`
  - Dockerized local environment

## System Architecture

```text
[ React  (frontend) ]
         |
         | HTTP/JSON (Bearer JWT)
         v
[ FastAPI backend ] ----[PostgreSQL]
       |   \
       |    \__ Optional external services:
       |          - Groq (LLM, recommendations/chat/risk)
       |          - Tavily (web citations)
       |          - SMTP (emails) / Twilio (SMS) / FCM (push)
       |
       \-- SSE --> Browser (live availability + price)
```

- Backend mounts routers under `/api/v1/*` and initializes DB tables on startup.
- Dynamic pricing and availability consider confirmed bookings and active seat locks.
- Notifications are persisted in DB; email/SMS/push are best-effort and optional.

## Installation & Setup

### Option A: Docker (recommended for local dev)

1) Copy env
```bash
cp env.example .env
# Edit values as needed (SECRET_KEY, SMTP_* if you want real emails, AI keys optional)
```

2) Start stack (Postgres, API, Frontend)
```bash
docker-compose up --build
```
- API: http://localhost:8080
- Docs: http://localhost:8080/docs
- Frontend: http://localhost:5173

3) Seed sample data (customers, providers, trips, notifications, bookings)
```bash
docker-compose exec web python scripts/seed.py
```

### Option B: Run locally without Docker

Prereqs: Python 3.12+, Node 20+, PostgreSQL 16+

1) Create database and set env
```bash
cp env.example .env
# Ensure DATABASE_URL points to your local Postgres:
# DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/app
```

2) Backend
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# API on http://127.0.0.1:8000 (adjust frontend VITE_API_BASE accordingly)
```

3) Frontend
```bash
cd frontend
npm install
# Optionally set API base (defaults to http://localhost:8080):
# export VITE_API_BASE=http://localhost:8000
npm run dev
```

4) Seed (from repo root)
```bash
# With backend running and DB reachable
python scripts/seed.py
```

Notes:
- Tables are auto-created on API start via `Base.metadata.create_all`.
- CORS allows `http://localhost:5173` by default.

## API or Module Overview

Base URL examples:
- Local (docker): `http://localhost:8080`
- Local (manual): `http://localhost:8000`

Auth uses Bearer JWT in `Authorization: Bearer <token>`. Token role drives access.

### Auth (OTP flow + JWT)
- POST `/api/v1/auth/customers/register/start` { email }
- POST `/api/v1/auth/customers/register/verify` { email, otp } -> { registration_token }
- POST `/api/v1/auth/customers/register/set-password` { email, registration_token, password }
- POST `/api/v1/auth/customers/login` form-encoded: username, password -> { access_token }
- Same for providers under `/api/v1/auth/providers/*`
- POST `/api/v1/auth/customers/deactivate`
- POST `/api/v1/auth/providers/deactivate`

Example:
```bash
curl -X POST http://localhost:8080/api/v1/auth/customers/register/start \
  -H 'Content-Type: application/json' \
  -d '{"email":"me@example.com"}'

curl -X POST http://localhost:8080/api/v1/auth/customers/register/verify \
  -H 'Content-Type: application/json' \
  -d '{"email":"me@example.com","otp":"123456"}'

curl -X POST http://localhost:8080/api/v1/auth/customers/register/set-password \
  -H 'Content-Type: application/json' \
  -d '{"email":"me@example.com","registration_token":"<token>","password":"secretpass"}'

curl -X POST http://localhost:8080/api/v1/auth/customers/login \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'username=me@example.com&password=secretpass'
```

### Services (Provider and Public)
- POST `/api/v1/services/` (provider) create a trip (mode, seat grid, stops...)
- PATCH `/api/v1/services/{trip_id}` (provider)
- DELETE `/api/v1/services/{trip_id}` (provider)
- GET `/api/v1/services/mine` (provider)
- GET `/api/v1/services/metrics` (provider aggregates)
- GET `/api/v1/services/browse?limit=20` (public upcoming active)
- GET `/api/v1/services/search?source=A&destination=B&travel_date=YYYY-MM-DD` (customer)
- GET `/api/v1/services/{trip_id}` detail + occupied seats
- GET `/api/v1/services/{trip_id}/segment-availability?from_index=&to_index=` (segment price + blocked seats)
- GET `/api/v1/services/{trip_id}/availability/stream` (SSE)

Example:
```bash
# Customer search (Bearer <token> required)
curl 'http://localhost:8080/api/v1/services/search?source=Delhi&destination=Agra&travel_date=2025-10-12' \
  -H 'Authorization: Bearer <token>'
```

### Bookings, Passengers, Payments
- POST `/api/v1/bookings/initiate` -> locks seats and returns amount + pay-by time
- GET `/api/v1/bookings/passengers` (saved profiles)
- POST `/api/v1/bookings/passengers` (upsert profile)
- POST `/api/v1/bookings/payment/start` -> sends email OTP, runs risk assess
- POST `/api/v1/bookings/payment/verify` -> confirms booking, sends notification
- POST `/api/v1/bookings/{booking_id}/cancel` -> handles penalties/refund state
- PATCH `/api/v1/bookings/{booking_id}/passengers` -> per-seat passenger edits
- GET `/api/v1/bookings/dashboard` -> your bookings summary
- GET `/api/v1/bookings/history?past_only=true`
- GET `/api/v1/bookings/history.csv|.pdf` (optionally `?category=upcoming|current|completed`)
- GET `/api/v1/bookings/dashboard.csv|.pdf` (same categories)
- Waitlist:
  - POST `/api/v1/bookings/waitlist/join`
  - GET `/api/v1/bookings/waitlist/{trip_id}/position`
  - GET `/api/v1/bookings/waitlist`

Example:
```bash
# Initiate booking (segment indices from service search result)
curl -X POST http://localhost:8080/api/v1/bookings/initiate \
  -H 'Authorization: Bearer <token>' -H 'Content-Type: application/json' \
  -d '{"trip_id":"<uuid>","from_index":0,"to_index":2,"seats":[{"seat_no":"1A","passenger_name":"Alice"}]}'

# Start + verify payment
curl -X POST http://localhost:8080/api/v1/bookings/payment/start \
  -H 'Authorization: Bearer <token>' -H 'Content-Type: application/json' \
  -d '{"booking_id":"<uuid>"}'

curl -X POST http://localhost:8080/api/v1/bookings/payment/verify \
  -H 'Authorization: Bearer <token>' -H 'Content-Type: application/json' \
  -d '{"payment_id":"<uuid>","otp":"123456"}'
```

### Notifications
- GET `/api/v1/notifications/customer`
- GET `/api/v1/notifications/provider`

### AI
- GET `/api/v1/ai/recommendations` (customer-based, recent history)
- GET `/api/v1/ai/recommendations/search?source=&destination=&travel_date=&optimize=balanced|cost|time|popularity`
- POST `/api/v1/ai/support` { message } (chat-style support)
- GET `/api/v1/ai/fraud-alerts` (provider in-app alerts)
- POST `/api/v1/ai/chat` { message, use_web?, session_id? } (persisted chat)
- GET `/api/v1/ai/chat/sessions`
- POST `/api/v1/ai/chat/sessions`
- GET `/api/v1/ai/chat/sessions/{session_id}/messages`
- GET `/api/v1/ai/status` (feature flags: groq/tavily)

Example:
```bash
curl -X POST http://localhost:8080/api/v1/ai/support \
  -H 'Authorization: Bearer <token>' -H 'Content-Type: application/json' \
  -d '{"message":"What is the refund policy if I cancel within 24 hours?"}'
```

## AI / ML / Automation

- Recommendations: Heuristic candidate scoring + optional LLM reranking (Groq). Search reranking supports cost/time/popularity modes.
- Support chat: Short answers grounded in recent account context; can pull 1–3 web citations via Tavily for policy-like questions.
- Fraud risk: Heuristics (many seats, last-minute, high amount, suspicious domain). Optional LLM refines risk score. Medium/high severity triggers provider fraud alerts.

The system runs fine without AI keys; it falls back to deterministic behavior.

## Non-Functional Qualities

- Designed to handle concurrent bookings with seat locks and consistent availability checks
- Reasonable defaults: dynamic pricing bounded to avoid extremes
- JWT-based auth with role gates; OTP flows to reduce spam accounts
- SSE for low-latency updates without complex infra
- Maintainable: typed models/schemas, clear routers and CRUD layer
- Developer-friendly: one-command local stack; seed data

## Configuration

Environment variables (see `env.example`):
- Required: `DATABASE_URL`, `SECRET_KEY`
- Optional general: `ACCESS_TOKEN_EXPIRE_MINUTES`, `OTP_EXPIRE_MINUTES`
- Email (optional): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`
- AI (optional): `GROQ_API_KEY`, `TAVILY_API_KEY`
- SMS (optional): `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM`
- Push (optional): `FCM_SERVICE_ACCOUNT_JSON`
- Frontend: `VITE_API_BASE` (defaults to `http://localhost:8080` for docker)

## Future Enhancements

- Real payment gateway integration and webhooks
- Provider ops: seat maps, manual waitlist promotions, refunds UI
- Stronger RBAC, audit logs, and rate limiting
- i18n and timezone UX across stops/segments
- Test coverage (unit/integration) and migrations with Alembic


<!-- # Team 

## Group3 

- Chayan Kumawat (220309)
-
-
-
- -->
