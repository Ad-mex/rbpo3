from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime
from typing import Dict, Any

@dataclass
class InboxEvent:
    """Event receiving from order_service from message broker (RabbitMQ)"""
    aggregate_id: UUID          # order.id
    event_type: str             # order.payment
    payload: Dict[str, Any]     # data about order

    id: UUID = field(default_factory=uuid4)
    received_at: datetime = field(default_factory=datetime.utcnow)