# run background process "consumer"

import asyncio

from src.order_service.core.db import async_session_factory
from src.config import RABBIT_URL
from src.order_service.core.messaging.consumer import OrderConsumer


async def main() -> None:
    consumer = OrderConsumer(
        session_factory=async_session_factory,
        rabbit_url=RABBIT_URL,
        poll_interval=1.0,
    )
    await consumer.start()


# the launch code only when the file is launched directly, not when imported
if __name__ == "__main__":
    asyncio.run(main())