# repo for unique inbox messages (after checking for processing)

from sqlalchemy.ext.asyncio import AsyncSession

from src.payment_service.core.entities import InboxEvent
from src.payment_service.core.db import InboxEventORM

# just for saving unique inbox events for logs/history
class InboxRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    def _to_domain(self, orm: InboxEventORM) -> InboxEvent:
        return InboxEvent(
            id=orm.id,
            aggregate_id=orm.aggregate_id,
            event_type=orm.event_type,
            payload=orm.payload,
            received_at=orm.received_at
        )

    def _to_orm(self, event: InboxEvent) -> InboxEventORM:
        return InboxEventORM(
            id=event.id,
            aggregate_id=event.aggregate_id,
            event_type=event.event_type,
            payload=event.payload,
            received_at=event.received_at
        )
        
    async def add(self, event: InboxEvent):
        orm_obj = self._to_orm(event)
        self._session.add(orm_obj)