from uuid import UUID
from decimal import Decimal
from datetime import datetime

from src.order_service.core.entities import Order, OrderStatus
from src.order_service.core.entities import OutboxEvent

class OrderService:
    """Making an order and the event of creation"""
    
    def create_order(
            self,
            user_id: UUID,
            amount: Decimal,
            description: str
    ) -> tuple[Order, OutboxEvent]:
        
        order = Order(
            user_id=user_id,
            amount=amount,
            description=description
        )

        event = OutboxEvent(
            aggregate_type="order",
            aggregate_id=order.id,
            event_type="order.created",
            payload={
                "order_id": str(order.id),
                "user_id": str(user_id),
                "event_type": "order.created",
                "amount": str(order.amount),
                "description": description,
                "created_at": order.created_at.isoformat()
            }
        )

        return order, event

    def update_status(
            self,
            order: Order,
            new_status: OrderStatus
            # reason: str | None = None
    ): # -> OutboxEvent | None:
        order.status = new_status
        order.updated_at = datetime.utcnow()

        """Creates an event for logs and for interaction with other services (when scaling)"""
        # if new_status in (OrderStatus.CANCELLED, OrderStatus.FINISHED):
            # return OutboxEvent(
                # aggregate_type="order",
                # aggregate_id=order.id,
                # event_type="order.status_chandeg",
                # payload={
                    # "order_id": str(order.id),
                    # "old_status": old_status.name,
                    # "new_status": new_status.name,
                    # "reason": reason,
                    # "changed_at": datetime.utcnow().isoformat()
                # }
            # )
        # return None