from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from uuid import UUID
from datetime import datetime
from typing import List

from src.order_service.core.entities import OutboxEvent
from src.order_service.core.db import OutboxEventORM

class OutboxRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    def _to_orm(self, event: OutboxEvent) -> OutboxEventORM:
        return OutboxEventORM(
            id=event.id,
            aggregate_type=event.aggregate_type,
            aggregate_id=event.aggregate_id,
            event_type=event.event_type,
            payload=event.payload,
            created_at=event.created_at,
            published_at=event.published_at
        )
    
    def _to_domain(self, orm: OutboxEventORM) -> OutboxEvent:
        return OutboxEvent(
            id=orm.id,
            aggregate_type=orm.aggregate_type,
            aggregate_id=orm.aggregate_id,
            event_type=orm.event_type,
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
    
    async def mark_published(self, event_id: UUID):
        await self._session.execute(
            update(OutboxEventORM)
            .where(OutboxEventORM.id == event_id)
            .values(published_at=datetime.utcnow())
        )