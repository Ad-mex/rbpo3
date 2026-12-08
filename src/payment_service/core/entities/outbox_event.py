from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime
from typing import Dict, Any

from .payment_status import PaymentStatus

@dataclass
class OutboxEvent:
    """Event sending to message broker and then to order_service (RabbitMQ)"""
    aggregate_id: UUID              # order.id
    payment_result: PaymentStatus   
    event_type: str                 # order.payment_fail or order.payment_success
    payload: Dict[str, Any]         # serialized data

    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=datetime.utcnow)

    # time when the event is sent to outbox_relay (and after to message broker)
    published_at: datetime | None = None
    
    def mark_published(self):
        self.published_at = datetime.utcnow()