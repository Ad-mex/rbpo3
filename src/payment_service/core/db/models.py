from sqlalchemy import String, Numeric, DateTime, Enum as SQLEnum, JSON
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from datetime import datetime
from enum import Enum
from sqlalchemy.orm import Mapped, mapped_column
from uuid import UUID
from typing import Dict, Any
from decimal import Decimal

from src.payment_service.core.entities import PaymentStatus
from src.payment_service.core.db.connection import Base

class PaymentStatusDB(str, Enum):
    FAIL = "fail"
    SUCCESS = "success"


class AccountsORM(Base):
    __tablename__ = "accounts"

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    balance: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")

# only for unique inbox events (after checking for processing)
class InboxEventORM(Base):
    __tablename__ = "inbox_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    aggregate_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OutboxEventORM(Base):
    __tablename__ = "outbox_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    aggregate_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payment_result: Mapped[PaymentStatus] = mapped_column(SQLEnum(PaymentStatusDB), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=True, index=True)