from uuid import uuid4
from sqlalchemy import String, Integer, Boolean, DateTime, func, ForeignKey, BigInteger, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ServiceProvider(Base):
    __tablename__ = "service_providers"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Provider profile fields
    legal_name: Mapped[str | None] = mapped_column(String, nullable=True)
    company_name: Mapped[str | None] = mapped_column(String, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str | None] = mapped_column(String, nullable=True)
    country: Mapped[str | None] = mapped_column(String, nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String, nullable=True)
    website: Mapped[str | None] = mapped_column(String, nullable=True)
    license_id: Mapped[str | None] = mapped_column(String, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String, nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSONB, default=dict)


class RegistrationOTP(Base):
    __tablename__ = "registration_otps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    actor: Mapped[str] = mapped_column(String(32), nullable=False)  # "customer" or "provider"
    hashed_otp: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    registration_token_hashed: Mapped[str | None] = mapped_column(String(255), nullable=True)
    registration_token_expires_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CustomerProfile(Base):
    __tablename__ = "customer_profiles"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), unique=True, nullable=False)
    loyalty_points: Mapped[int] = mapped_column(BigInteger, default=0)
    preferences: Mapped[dict] = mapped_column(JSONB, default=dict)

    customer: Mapped["Customer"] = relationship("Customer", backref="profile", uselist=False)


class FamilyProfile(Base):
    __tablename__ = "family_profiles"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    id_doc: Mapped[str | None] = mapped_column(String)
    age: Mapped[int | None] = mapped_column(Integer)
    phone: Mapped[str | None] = mapped_column(String)

    customer: Mapped["Customer"] = relationship("Customer", backref="family_profiles")


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    provider_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("service_providers.id"), nullable=False)
    mode: Mapped[str] = mapped_column(String, nullable=False)  # bus train flight ferry
    origin: Mapped[str] = mapped_column(String, nullable=False)
    destination: Mapped[str] = mapped_column(String, nullable=False)
    depart_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False)
    arrive_at: Mapped[DateTime] = mapped_column(DateTime, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_price: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft")  # draft active fully_booked completed cancelled
    seat_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    seat_cols: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    provider: Mapped["ServiceProvider"] = relationship("ServiceProvider", backref="trips")
    seats: Mapped[list["Seat"]] = relationship("Seat", backref="trip", cascade="all, delete-orphan")
    stops: Mapped[list["TripStop"]] = relationship("TripStop", backref="trip", cascade="all, delete-orphan", order_by="TripStop.sequence")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    trip_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("trips.id"), nullable=False)
    ref: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    state: Mapped[str] = mapped_column(String, default="pending_payment")  # initiated pending_payment confirmed cancelled rescheduled
    total_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    penalty_amount: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[DateTime] = mapped_column(DateTime, default=func.now())

    customer: Mapped["Customer"] = relationship("Customer", backref="bookings")
    trip: Mapped["Trip"] = relationship("Trip", backref="bookings")


class BookingItem(Base):
    __tablename__ = "booking_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("bookings.id"), nullable=False)
    seat_no: Mapped[str] = mapped_column(String, nullable=False)
    # Segment of the trip this seat is booked for: indices into the ordered stop list
    # inclusive of from_index, exclusive of to_index
    from_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    to_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passenger_name: Mapped[str] = mapped_column(String, nullable=False)
    passenger_id_doc: Mapped[str | None] = mapped_column(String)
    passenger_age: Mapped[int | None] = mapped_column(Integer)
    passenger_gender: Mapped[str | None] = mapped_column(String)
    passenger_nationality: Mapped[str | None] = mapped_column(String)
    passenger_profile_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("passenger_profiles.id"))
    fare_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)


class Seat(Base):
    __tablename__ = "seats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("trips.id"), nullable=False)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    col_number: Mapped[int] = mapped_column(Integer, nullable=False)
    seat_no: Mapped[str] = mapped_column(String, nullable=False)
    is_occupied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class TripStop(Base):
    __tablename__ = "trip_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("trips.id"), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    location: Mapped[str] = mapped_column(String, nullable=False)
    arrive_at: Mapped[DateTime | None] = mapped_column(DateTime)
    depart_at: Mapped[DateTime | None] = mapped_column(DateTime)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("bookings.id"), unique=True, nullable=False)
    state: Mapped[str] = mapped_column(String, default="initiated")  # initiated authorized failed completed refunded
    provider_ref: Mapped[str | None] = mapped_column(String)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    attempted_at: Mapped[DateTime] = mapped_column(DateTime, default=func.now())
    completed_at: Mapped[DateTime | None] = mapped_column(DateTime)
    otp_hashed: Mapped[str | None] = mapped_column(String(255))
    otp_expires_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True))


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("bookings.id"), unique=True, nullable=False)
    provider_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("service_providers.id"), nullable=False)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str | None] = mapped_column(Text)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[PGUUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=True)
    provider_id: Mapped[PGUUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("service_providers.id"), nullable=True)
    type: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String, nullable=False)  # email sms push inapp
    sent_at: Mapped[DateTime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="sent")
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)


class SeatLock(Base):
    __tablename__ = "seat_locks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("trips.id"), nullable=False)
    booking_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("bookings.id"), nullable=False)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    seat_no: Mapped[str] = mapped_column(String, nullable=False)
    # Segment indices [from_index, to_index) for which the seat is locked
    from_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    to_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passenger_name: Mapped[str] = mapped_column(String, nullable=False)
    passenger_age: Mapped[int | None] = mapped_column(Integer)
    passenger_gender: Mapped[str | None] = mapped_column(String)
    passenger_nationality: Mapped[str | None] = mapped_column(String)
    passenger_id_doc: Mapped[str | None] = mapped_column(String)
    passenger_profile_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("passenger_profiles.id"))
    expires_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False)


class PassengerProfile(Base):
    __tablename__ = "passenger_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String)
    nationality: Mapped[str | None] = mapped_column(String)
    id_doc: Mapped[str | None] = mapped_column(String)

    __table_args__ = (
        UniqueConstraint("customer_id", "name", "id_doc", name="uq_passenger_unique"),
    )


# AI Chat tables
class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), index=True, nullable=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_message_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    customer: Mapped["Customer"] = relationship("Customer", backref="chat_sessions")
    messages: Mapped[list["ChatMessage"]] = relationship("ChatMessage", backref="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    session_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("chat_sessions.id"), index=True, nullable=False)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list[str] | None] = mapped_column(JSONB, default=list)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    customer: Mapped["Customer"] = relationship("Customer")


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("trips.id"), nullable=False, index=True)
    customer_id: Mapped[PGUUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("customers.id"), nullable=False, index=True)
    desired_seats: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)  # active promoted cancelled
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    booking_id: Mapped[PGUUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("bookings.id"), nullable=True)

    __table_args__ = (
        UniqueConstraint("trip_id", "customer_id", name="uq_waitlist_trip_customer"),
    )

