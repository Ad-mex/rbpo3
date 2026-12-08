from enum import Enum, auto
from decimal import Decimal
from datetime import datetime
from uuid import UUID, uuid4
from dataclasses import dataclass, field

class OrderStatus(Enum):
    NEW = auto()
    FINISHED = auto()
    CANCELLED = auto()

@dataclass
class Order:
    user_id: UUID
    amount: Decimal
    description: str
    id: UUID = field(default_factory=uuid4)
    status: OrderStatus = field(default=OrderStatus.NEW)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def complete(self):
        self.status = OrderStatus.FINISHED
        self.updated_at = datetime.utcnow()

    def cancelled(self):
        self.status = OrderStatus.CANCELLED
        self.updated_at = datetime.utcnow()