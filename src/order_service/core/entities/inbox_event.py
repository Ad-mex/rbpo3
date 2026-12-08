from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime
from typing import Dict, Any

@dataclass
class InboxEvent:
    """Event receiving from payment_service from message broker (RabbitMQ)"""
    aggregate_id: UUID          # order.id
    event_type: str             # order.payment_fail or order.payment_success
    payload: Dict[str, Any]     # data about payment

    id: UUID = field(default_factory=uuid4)
    received_at: datetime = field(default_factory=datetime.utcnow)