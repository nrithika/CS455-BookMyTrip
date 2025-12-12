from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field
from datetime import datetime, date
from uuid import UUID


RoleLiteral = Literal["customer", "provider"]


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str
    role: Optional[RoleLiteral] = None


# Customer / ServiceProvider schemas

class CustomerBase(BaseModel):
    email: EmailStr


class CustomerCreate(CustomerBase):
    password: str = Field(min_length=8)


class CustomerRead(CustomerBase):
    id: UUID
    is_active: bool

    class Config:
        from_attributes = True


class ServiceProviderBase(BaseModel):
    email: EmailStr


class ServiceProviderCreate(ServiceProviderBase):
    password: str = Field(min_length=8)


class ServiceProviderRead(ServiceProviderBase):
    id: UUID
    is_active: bool

    class Config:
        from_attributes = True


class ServiceProviderProfileUpdate(BaseModel):
    legal_name: str | None = None
    company_name: str | None = None
    description: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    website: str | None = None
    license_id: str | None = None
    contact_email: EmailStr | None = None


class ServiceProviderProfileRead(BaseModel):
    id: UUID
    email: EmailStr
    legal_name: str | None = None
    company_name: str | None = None
    description: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    website: str | None = None
    license_id: str | None = None
    contact_email: EmailStr | None = None
    is_active: bool

    class Config:
        from_attributes = True


# OTP Registration Schemas

class OTPStartRequest(BaseModel):
    email: EmailStr


class OTPVerifyRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=8)


class RegistrationTokenResponse(BaseModel):
    registration_token: str


class SetPasswordRequest(BaseModel):
    email: str
    registration_token: str
    password: str = Field(min_length=8)


# Service creation schemas

class SeatInput(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    seat_no: str
    occupied: bool = False


class ServiceCreate(BaseModel):
    mode: Literal["bus", "train", "flight", "ferry"]
    origin: str
    destination: str
    depart_at: datetime
    arrive_at: datetime
    base_price: int = Field(ge=0)
    seat_rows: int = Field(ge=1)
    seat_cols: int = Field(ge=1)
    occupied_seats: list[SeatInput] = []
    stops: list[dict] = []  # each: {sequence:int, location:str, arrive_at:datetime|null, depart_at:datetime|null}


class ServiceRead(BaseModel):
    id: UUID
    provider_id: UUID
    mode: str
    origin: str
    destination: str
    depart_at: datetime
    arrive_at: datetime
    base_price: int
    dynamic_price: int
    seat_rows: int
    seat_cols: int

    class Config:
        from_attributes = True


class ServiceUpdate(BaseModel):
    origin: str | None = None
    destination: str | None = None
    depart_at: datetime | None = None
    arrive_at: datetime | None = None
    base_price: int | None = None
    seat_rows: int | None = None
    seat_cols: int | None = None
    status: str | None = None
    # When provided, replaces the full set of stops. Each item: {sequence:int, location:str, arrive_at?:datetime|null, depart_at?:datetime|null}
    stops: list[dict] | None = None


class ServiceDetail(ServiceRead):
    stops: list['StopRead'] = []
    occupied_seats: list[str] = []
    provider: 'ServiceProviderProfileRead | None' = None


class StopRead(BaseModel):
    sequence: int
    location: str
    arrive_at: datetime | None = None
    depart_at: datetime | None = None


class ServiceSearchItem(BaseModel):
    id: str
    provider_id: str
    mode: str
    origin: str
    destination: str
    depart_at: datetime
    arrive_at: datetime
    base_price: int
    dynamic_price: int
    seat_rows: int
    seat_cols: int
    owned_seats: list[str]
    stops: list[StopRead]
    # Optional segment details for the searched source/destination within this service
    segment_from_index: int | None = None
    segment_to_index: int | None = None
    segment_price: int | None = None
    # Provider details
    provider: 'ServiceProviderProfileRead | None' = None


# Booking + Payment schemas

class BookingInitiateRequest(BaseModel):
    trip_id: str
    seats: list[dict]  # [{seat_no, passenger_name, passenger_age, passenger_gender, passenger_nationality, passenger_id_doc?, passenger_profile_id?}]
    # Segment indices [from_index, to_index) for which to book all seats
    from_index: int
    to_index: int


class BookingInitiateResponse(BaseModel):
    booking_id: str
    ref: str
    amount: int
    pay_expires_at: datetime
    seats_locked: list[dict]


class BookingPassengerUpdateItem(BaseModel):
    seat_no: str
    # either link to a saved profile or pass custom fields below
    passenger_profile_id: int | None = None
    passenger_name: str | None = None
    passenger_age: int | None = None
    passenger_gender: str | None = None
    passenger_nationality: str | None = None
    passenger_id_doc: str | None = None


class BookingPassengerUpdateRequest(BaseModel):
    items: list[BookingPassengerUpdateItem]


class BookingChangeRequest(BaseModel):
    new_trip_id: str
    seats: list[dict]  # [{seat_no, passenger_name, passenger_age, passenger_gender, passenger_nationality, passenger_id_doc?, passenger_profile_id?}]
    # Segment indices [from_index, to_index) for which to book all seats
    from_index: int
    to_index: int


class BookingChangeResponse(BaseModel):
    old_booking_id: str
    old_booking_ref: str
    new_booking_id: str
    new_booking_ref: str
    old_booking_amount: int
    new_booking_amount: int
    penalty_amount: int
    refund_amount: int
    amount_due: int  # Positive = user owes money, Negative = refund to user, Zero = no payment needed
    pay_expires_at: datetime
    seats_locked: list[dict]


class PassengerProfileCreate(BaseModel):
    name: str
    age: int | None = None
    gender: str | None = None
    nationality: str | None = None
    id_doc: str | None = None


class PassengerProfileRead(BaseModel):
    id: int
    name: str
    age: int | None = None
    gender: str | None = None
    nationality: str | None = None
    id_doc: str | None = None

    class Config:
        from_attributes = True


class PaymentStartResponse(BaseModel):
    payment_id: str
    amount: int
    otp_sent: bool


class PaymentVerifyRequest(BaseModel):
    payment_id: str
    otp: str = Field(min_length=4, max_length=8)


# Added to accept JSON body for starting payment
class PaymentStartRequest(BaseModel):
    booking_id: str


# Dashboard schemas

class DashboardPassengerItem(BaseModel):
    seat_no: str
    name: str
    age: int | None = None
    gender: str | None = None
    nationality: str | None = None
    id_doc: str | None = None
    fare_amount: int


class DashboardBooking(BaseModel):
    booking_id: str
    ref: str
    state: str
    total_amount: int
    penalty_amount: int
    created_at: datetime
    trip_id: str
    mode: str
    origin: str
    destination: str
    depart_at: datetime
    arrive_at: datetime
    payment_state: str | None = None
    payment_amount: int | None = None
    # Optional refund exposure for UI clarity
    refund_amount: int | None = None
    items: list[DashboardPassengerItem]


# AI Schemas

class AIRecommendationItem(BaseModel):
    trip_id: str
    mode: str
    origin: str
    destination: str
    depart_at: datetime
    arrive_at: datetime | None = None
    score: float = 0.0
    rationale: str | None = None


class AIRecommendationsResponse(BaseModel):
    items: list[AIRecommendationItem]


class AISupportRequest(BaseModel):
    message: str


class AISupportResponse(BaseModel):
    response: str


# Full chat schemas for AI Chat page
class AIChatMessage(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    citations: list[str] | None = None


class AIChatRequest(BaseModel):
    message: str
    use_web: bool = False
    session_id: str | None = None


class AIChatResponse(BaseModel):
    session_id: str
    messages: list[AIChatMessage]


class AIFraudAlert(BaseModel):
    id: int
    booking_ref: str | None = None
    severity: str
    title: str
    body: str
    created_at: datetime | None = None


# Chat history schemas
class ChatSessionCreate(BaseModel):
    title: str | None = None


class ChatSessionRead(BaseModel):
    id: UUID
    title: str | None = None
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None = None

    class Config:
        from_attributes = True


class ChatMessageCreate(BaseModel):
    message: str
    use_web: bool = False


class ChatMessageRead(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    citations: list[str] | None = None
    created_at: datetime

    class Config:
        from_attributes = True


# Waitlist schemas

class WaitlistJoinRequest(BaseModel):
    trip_id: str
    desired_seats: int = Field(ge=1, le=10, default=1)


class WaitlistJoinResponse(BaseModel):
    entry_id: int
    trip_id: str
    desired_seats: int
    status: str
    position: int


class WaitlistPositionResponse(BaseModel):
    trip_id: str
    position: int | None


class WaitlistEntryRead(BaseModel):
    id: int
    trip_id: str
    desired_seats: int
    status: str
    created_at: datetime
    position: int

    class Config:
        from_attributes = True
