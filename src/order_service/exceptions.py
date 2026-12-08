from uuid import UUID

class OrderCreationError(Exception):
    pass

class OrderNotFoundError(Exception):
    def __init__(self, order_id: UUID):
        self.order_id = order_id
        message = f"Order {order_id} not found"
        super().__init__(message)