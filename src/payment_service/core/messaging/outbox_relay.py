# async interaction outbox_repo and rabbitMQ

import asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from src.payment_service.core.db import OutboxRepository
from src.payment_service.core.messaging import PaymentEventPublisher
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
        self._publisher: PaymentEventPublisher | None = None
        self._running = False                                   # stopping flag

    async def start(self):
        self._publisher = PaymentEventPublisher(self._rabbit_url)
        await self._publisher.connect()

        self._running = True
        print("[PaymentOutboxRelay] Started")

        while self._running:
            try:
                await self._process_batch()
            except Exception as e:
                print(f"[PaymentOutboxRelay] Batch error: {e}")

                # sleeps more to avoid spamming logs
                await asyncio.sleep(5)

            await asyncio.sleep(self._poll_interval)

    async def _process_batch(self):
        if self._publisher is None:
            raise RuntimeError("PaymentPublisher not connected")

        async with self._session_factory() as session:
            outbox_repo = OutboxRepository(session)
            events = await outbox_repo.get_unpublished()

            if not events:
                return
            
            print(f"[PaymentOutboxRelay] Processing {len(events)} events")

            for event in events:
                try:
                    await self._publisher.publish_payment_result(
                        event=event
                    )

                    event.mark_published()
                    await outbox_repo.mark_published(event.id)
                except Exception as e:
                    await session.rollback()
                    print(f"[PaymentOutboxRelay] Failed to publish {event.id}: {e}")

                    break
            else:
                # All events published successfully
                await session.commit()
                print("[PaymentOutboxRelay] Batch committed")


    async def stop(self):
        self._running = False
        if self._publisher:
            await self._publisher.close()
        print("[PaymentOutboxRelay] Stopped")