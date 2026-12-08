from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from typing import List
from uuid import UUID
from datetime import datetime

from src.payment_service.core.entities import OutboxEvent
from src.payment_service.core.db import OutboxEventORM
from src.payment_service.core.entities import PaymentStatus
from src.payment_service.core.db import PaymentStatusDB

class OutboxRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    def _to_orm(self, event: OutboxEvent) -> OutboxEventORM:
        return OutboxEventORM(
            id=event.id,
            aggregate_id=event.aggregate_id,
            event_type=event.event_type,
            payment_result=PaymentStatusDB[event.payment_result.name],
            payload=event.payload,
            created_at=event.created_at,
            published_at=event.published_at
        )

    def _to_domain(self, orm: OutboxEventORM) -> OutboxEvent:
        return OutboxEvent(
            id=orm.id,
            aggregate_id=orm.aggregate_id,
            event_type=orm.event_type,
            payment_result=PaymentStatus[orm.payment_result.name.upper()],
            payload=orm.payload,
            created_at=orm.created_at,
            published_at=orm.published_at
        )

    async def add(self, event: OutboxEvent):
        orm_obj = self._to_orm(event)
        self._session.add(orm_obj)

    async def get_unpublished(self, limit: int = 100) -> List[OutboxEvent]:
        result = await self._session.execute(
            select(OutboxEventORM)
            .where(OutboxEventORM.published_at.is_(None))
            .order_by(OutboxEventORM.created_at)
            .limit(limit)
        )

        return [self._to_domain(orm) for orm in result.scalars().all()]

    # O(log(n)), where n = size(outbox_repo)
    async def exists_by_aggregate_id(self, aggregate_id: UUID) -> bool:
        result = await self._session.execute(
            select(OutboxEventORM)
            .where(OutboxEventORM.aggregate_id == aggregate_id)
            .limit(1)
        )
        return result.scalar_one_or_none() is not None  # True if event exists

    async def mark_published(self, event_id: UUID):
        await self._session.execute(
            update(OutboxEventORM)
            .where(OutboxEventORM.id == event_id)
            .values(published_at=datetime.utcnow())
        )