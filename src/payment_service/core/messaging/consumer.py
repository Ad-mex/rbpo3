# reads order.payment and sends a batch of InboxEvent's to PaymentService (_process_event)

# checks inbox messages (before creating InboxEvent objs) for processing using outbox_repo
# adds unique InboxEvent's to inbox_repo

# acks order.payment

import json
import aio_pika
import asyncio
from aio_pika.abc import AbstractRobustConnection, AbstractChannel, AbstractQueue
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from typing import List, Tuple
from aio_pika.abc import AbstractIncomingMessage
from uuid import UUID
from decimal import Decimal
from datetime import datetime

from src.payment_service.core.db import InboxRepository, OutboxRepository, AccountsRepository
from src.config import RABBIT_URL
from src.payment_service.core.entities import InboxEvent, OutboxEvent
from src.payment_service.core.services import PaymentService

# TODO: change print's to logger
class PaymentConsumer:
    """
    Background process: runs independently of the main application.
    """

    EXCHANGE_NAME = "orders"
    ROUTING_KEY = "order.created"
    QUEUE_NAME = "order.payment"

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
                "x-dead-letter-routing-key": f"{self.QUEUE_NAME}.dlq"
            }
        )

        self._running = True
        print("[PaymentConsumer] Started")
        print(f"[PaymentConsumer] Connected to {self.EXCHANGE_NAME}, queue {self.QUEUE_NAME}")

        while self._running:
            try:
                await self._process_batch(queue)
            except Exception as e:
                print(f"[PaymentConsumer] Batch error: {e}")

                # sleeps more to avoid spamming logs
                await asyncio.sleep(5)
            
            await asyncio.sleep(self._poll_interval)

    async def _get_unique_events(
        self, 
        outbox_repo: OutboxRepository, 
        queue: AbstractQueue, 
        limit: int = 100
        ) -> List[Tuple[InboxEvent, AbstractIncomingMessage]] | None:

        raw_messages_batch = []
        for _ in range(limit):
            message = await queue.get(fail=False)  # fail=False - not wait if queue is empty
            if message is None:
                break
            raw_messages_batch.append(message)

        if not raw_messages_batch:
            return None

        unique_messages = []

        # O(m * log(n)), where n = size(outbox_repo), m = size(raw_messages_batch)
        for message in raw_messages_batch:
            try:
                body = json.loads(message.body.decode())
                aggregate_id = UUID(body["order_id"])
            except Exception as e:
                print(f"[PaymentConsumer] Malformed message, sending to DLQ: {e}")
                await message.reject(requeue=False)
                continue
            if await outbox_repo.exists_by_aggregate_id(aggregate_id):
                await message.ack()     # idempotency
                continue
            unique_messages.append(message)

        if not unique_messages:
            return None

                # list of (inbox_event, message)
        events = []
        for message in unique_messages:
            try:
                body = json.loads(message.body.decode())
                order_id = UUID(body["order_id"])
                user_id = UUID(body["user_id"])
                amount = Decimal(body["amount"])
                description = body["description"]
                created_at = datetime.fromisoformat(body["created_at"])
            except Exception as e:
                print(f"[PaymentConsumer] Malformed message (fields), sending to DLQ: {e}")
                await message.reject(requeue=False)
                continue

            events.append((InboxEvent(
                aggregate_id=order_id,
                event_type="order.payment",
                payload={
                    "order_id": str(order_id),
                    "user_id": str(user_id),
                    "amount": str(amount),
                    "description": description,
                    "created_at": created_at.isoformat(),
                    "event_type": "order.payment"
                }
            ), message))

        return events

    async def _process_event(self, event: InboxEvent, payment_service: PaymentService) -> OutboxEvent:
        await payment_service.create_account(UUID(event.payload["user_id"]))
        
        return await payment_service.pay_for_order(
            order_id=event.aggregate_id,    # because it's the same as order_id in the payload
            user_id=UUID(event.payload["user_id"]),
            amount=Decimal(event.payload["amount"]),
            description=event.payload["description"],
            created_at=datetime.fromisoformat(event.payload["created_at"])
        )
        
    async def _process_batch(self, queue: AbstractQueue):
        if self._channel is None:
            raise RuntimeError("Channel not connected")

        async with self._session_factory() as session:
            accounts_repo = AccountsRepository(session)
            inbox_repo = InboxRepository(session)
            outbox_repo = OutboxRepository(session)
            payment_service = PaymentService(accounts_repo)

            events = await self._get_unique_events(outbox_repo, queue)
            if events is None:
                return

            print(f"[PaymentConsumer] Processing {len(events)} events")

            for (event, message) in events:
                try:
                    outbox_event = await self._process_event(event, payment_service)
                    await inbox_repo.add(event)
                    await outbox_repo.add(outbox_event)
                except Exception as e:
                    await session.rollback()
                    print(f"[PaymentConsumer] Failed to process {event.id}: {e}")
                    await message.reject(requeue=False)
                    break
            else:
                # All events processed successfully
                await session.commit()

                # ack processed messages from order.payment queue
                for (_, message) in events:
                    await message.ack()

                print("[PaymentConsumer] Batch committed")

    async def stop(self):
        self._running = False
        if self._connection:
            await self._connection.close()
        print("[PaymentConsumer] Stopped")