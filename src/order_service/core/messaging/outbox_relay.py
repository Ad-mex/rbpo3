# async interaction outbox_repo and rabbitMQ

import asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from src.order_service.core.db import OutboxRepository
from src.order_service.core.messaging import OrderEventPublisher
from src.config import RABBIT_URL

# TODO: change print's to logger
class OutboxRelay:
    """
    Background process: runs independently of the main application.
    Reads outbox_events from outbox_repo and sends them to RabbitMQ
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        rabbit_url: str = RABBIT_URL,
        poll_interval: float = 1.0
    ):
        self._session_factory = session_factory                 # fabric session SQLAlchemy
        self._rabbit_url = rabbit_url                           
        self._poll_interval = poll_interval                     # DB polling interval
        self._publisher: OrderEventPublisher | None = None
        self._running = False                                   # stopping flag

    async def start(self):
        self._publisher = OrderEventPublisher(self._rabbit_url)
        await self._publisher.connect()

        self._running = True
        print("[OrderOutboxRelay] Started")

        while self._running:
            try:
                await self._process_batch()
            except Exception as e:
                print(f"[OrderOutboxRelay] Batch error: {e}")

                # sleeps more to avoid spamming logs
                await asyncio.sleep(5)

            await asyncio.sleep(self._poll_interval)

    async def _process_batch(self):
        if self._publisher is None:
            raise RuntimeError("OrderPublisher not connected")

        async with self._session_factory() as session:
            outbox_repo = OutboxRepository(session)
            events = await outbox_repo.get_unpublished()

            if not events:
                return
            
            print(f"[OrderOutboxRelay] Processing {len(events)} events")

            for event in events:
                try:
                    await self._publisher.publish_order_created(
                        event=event
                    )

                    event.mark_published()
                    await outbox_repo.mark_published(event.id)
                except Exception as e:
                    await session.rollback()
                    print(f"[OrderOutboxRelay] Failed to publish {event.id}: {e}")

                    break
            else:
                # All events published successfully
                await session.commit()
                print("[OrderOutboxRelay] Batch committed")


    async def stop(self):
        self._running = False
        if self._publisher:
            await self._publisher.close()
        print("[OrderOutboxRelay] Stopped")