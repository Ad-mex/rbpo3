# reads order.status.payment_fail RK and sends data (mb create InboxEvent for this) to OrderService
# reads order.status.payment_success RK and sends data (mb create InboxEvent for this) to OrderService

# acks order.status.payment_fail and order.status.payment_success

from src.order_service.core.entities import InboxEvent
from src.config import RABBIT_URL
from src.order_service.core.services import OrderService
from src.order_service.core.entities import OrderStatus
from src.order_service.core.db import OrderRepository
from src.order_service.exceptions import OrderNotFoundError

import asyncio
import aio_pika
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from aio_pika.abc import AbstractRobustConnection, AbstractChannel, AbstractIncomingMessage
from enum import Enum
from aio_pika.abc import AbstractQueue
from typing import List, Tuple
import json
from uuid import UUID
from decimal import Decimal
from datetime import datetime

class RoutingKey(Enum):
    PAYMENT_FAIL = "order.payment_fail"
    PAYMENT_SUCCESS = "order.payment_success"


# TODO: change print's to logger
class OrderConsumer:
    """
    Background process: runs independently of the main application.
    """

    EXCHANGE_NAME = "orders"
    QUEUE_NAME = "order.status"

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        rabbit_url: str = RABBIT_URL,
        poll_interval: float = 1.0,
    ):
        self.rabbit_url = rabbit_url
        self._session_factory = session_factory
        self._poll_interval = poll_interval
        self._connection: AbstractRobustConnection | None = None
        self._channel: AbstractChannel | None = None
        self._running = False

    async def start(self):
        self._connection = await aio_pika.connect_robust(self.rabbit_url)
        self._channel = await self._connection.channel()

        queue = await self._channel.declare_queue(
            name=self.QUEUE_NAME,
            durable=True,
            arguments={
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": f"{self.QUEUE_NAME}.dlq",
            },
        )

        self._running = True
        print("[OrderConsumer] Started")
        print(
            f"[OrderConsumer] Connected to {self.EXCHANGE_NAME}, queue {self.QUEUE_NAME}"
        )

        while self._running:
            try:
                await self._process_batch(queue)
            except Exception as e:
                print(f"[OrderConsumer] Batch error: {e}")

                # sleeps more to avoid spamming logs
                await asyncio.sleep(5)

            await asyncio.sleep(self._poll_interval)

    async def _get_inbox_events(
        self, 
        queue: AbstractQueue, 
        limit: int = 100
        ) -> List[Tuple[InboxEvent, AbstractIncomingMessage]] | None:

        # without checking for uniqueness because the changes are idempotent
        raw_messages_batch = []
        for _ in range(limit):
            message = await queue.get(fail=False)  # fail=False - not wait if queue is empty
            if message is None:
                break
            raw_messages_batch.append(message)

        if not raw_messages_batch:
            return None

        # list of (inbox_event, message)
        events = []
        for message in raw_messages_batch:
            try:
                body = json.loads(message.body.decode())
                order_id = UUID(body["order_id"])
                user_id = UUID(body["user_id"])
                payment_result = body["payment_result"]
                amount = Decimal(body["amount"])
                description = body["description"]
                created_at = datetime.fromisoformat(body["created_at"])
            except Exception as e:
                print(f"[OrderConsumer] Malformed message, sending to DLQ: {e}")
                await message.reject(requeue=False)
                continue

            events.append((InboxEvent(
                aggregate_id=order_id,
                event_type=f"order.payment_{payment_result.lower()}",
                payload={
                    "order_id": str(order_id),
                    "user_id": str(user_id),
                    "payment_result": payment_result,
                    "amount": str(amount),
                    "description": description,
                    "created_at": created_at.isoformat(),
                    "event_type": f"order.payment_{payment_result.lower()}"
                }
            ), message))

        return events

    async def _process_event(self, event: InboxEvent, order_service: OrderService, order_repo: OrderRepository) -> None:
        order = await order_repo.get_by_id(event.aggregate_id, UUID(event.payload["user_id"]))
        if order is None:
            raise OrderNotFoundError(event.aggregate_id)

        if event.event_type == RoutingKey.PAYMENT_FAIL.value:
            order_service.update_status(order, OrderStatus.CANCELLED)
        elif event.event_type == RoutingKey.PAYMENT_SUCCESS.value:
            order_service.update_status(order, OrderStatus.FINISHED)

        await order_repo.update(order)
        
    async def _process_batch(self, queue: AbstractQueue):
        if self._channel is None:
            raise RuntimeError("Channel not connected")

        async with self._session_factory() as session:
            order_repo = OrderRepository(session)
            order_service = OrderService()

            events = await self._get_inbox_events(queue)
            if events is None:
                return

            print(f"[OrderConsumer] Processing {len(events)} events")

            for (event, message) in events:
                try:
                    await self._process_event(event, order_service, order_repo)
                except Exception as e:
                    await session.rollback()
                    print(f"[OrderConsumer] Failed to process {event.id}: {e}")
                    await message.reject(requeue=False)
                    break
            else:
                # All events processed successfully
                await session.commit()

                # ack processed messages from order.status queue
                for (_, message) in events:
                    await message.ack()

                print("[OrderConsumer] Batch committed")

    async def stop(self):
        self._running = False
        if self._connection:
            await self._connection.close()
        print("[OrderConsumer] Stopped")
