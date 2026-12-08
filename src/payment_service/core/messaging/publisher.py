# asynchronously publishes messages to order_service

import json
import aio_pika
from datetime import datetime
from aio_pika.abc import AbstractRobustConnection, AbstractChannel, AbstractExchange

from src.config import RABBIT_URL
from src.payment_service.core.entities import OutboxEvent

# TODO: change print's to logger
class PaymentEventPublisher:
    EXCHANGE_NAME = "orders"
    QUEUE_NAME = "order.status"

    def __init__(self, rabbit_url: str = RABBIT_URL):
        self.rabbit_url = rabbit_url
        self._connection: AbstractRobustConnection | None = None
        self._channel: AbstractChannel | None = None
        self._exchange: AbstractExchange | None = None

    async def connect(self):
        self._connection = await aio_pika.connect_robust(self.rabbit_url)
        self._channel = await self._connection.channel()

        self._exchange = await self._channel.declare_exchange(
            name=self.EXCHANGE_NAME,
            type=aio_pika.ExchangeType.TOPIC,   # TOPIC type for scaling (for example, routnig_key's masks)
            durable=True
        )

        queue = await self._channel.declare_queue(
            name=self.QUEUE_NAME,
            durable=True,
            arguments={
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": f"{self.QUEUE_NAME}.dlq"
            }
        )

        await queue.bind(self._exchange, routing_key="order.payment_fail")
        await queue.bind(self._exchange, routing_key="order.payment_success")

        # DLQ for failed messages
        await self._channel.declare_queue(
            f"{self.QUEUE_NAME}.dlq",
            durable=True
        )

        print(f"[PaymentPublisher] Connected to {self.EXCHANGE_NAME}, queue {self.QUEUE_NAME}")

    async def publish_payment_result(
            self,
            event: OutboxEvent
    ):
        message = aio_pika.Message(
            body=json.dumps(event.payload).encode("utf-8"),
            content_type="application/json",
            message_id=str(event.aggregate_id),
            correlation_id=str(event.aggregate_id),
            delivery_mode=aio_pika.DeliveryMode.NOT_PERSISTENT,
            timestamp=datetime.utcnow()
        )

        if self._exchange is None:
            raise RuntimeError("PaymentPublisher not connected")

        await self._exchange.publish(
            message,
            routing_key=event.event_type
        )
        print(f"[PaymentPublisher] Sent {event.event_type}: {event.aggregate_id}")

    async def close(self):
        if self._connection:
            await self._connection.close()
            print("[PaymentPublisher] Connection closed")