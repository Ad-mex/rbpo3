from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from src.order_service.core.entities.order import Order, OrderStatus
from src.order_service.core.db import OrderORM, OrderStatusDB

# robust handling of orm <-> domain types
def _order_status_to_domain(orm_status: OrderStatusDB | str | OrderStatus) -> OrderStatus:
    if isinstance(orm_status, OrderStatus):
        return orm_status
    if isinstance(orm_status, OrderStatusDB):
        return OrderStatus[orm_status.name]
    s = str(orm_status)
    if s in OrderStatus.__members__:
        return OrderStatus[s]
    return OrderStatus[s.upper()]


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    def _to_domain(self, orm: OrderORM) -> Order:
        return Order(
            id = orm.id,
            user_id=orm.user_id,
            amount=orm.amount,
            description=orm.description,
            status=_order_status_to_domain(orm.status),
            created_at=orm.created_at,
            updated_at=orm.updated_at
        )
    
    def _to_orm(self, order: Order) -> OrderORM:
        return OrderORM(
            id=order.id,
            user_id=order.user_id,
            amount=order.amount,
            description=order.description,
            status=OrderStatusDB[order.status.name],
            created_at=order.created_at,
            updated_at=order.updated_at
        )
    
    async def add(self, order: Order):
        orm_obj = self._to_orm(order)
        self._session.add(orm_obj)

    async def get_by_id(self, order_id: UUID, user_id: UUID | None) -> Order | None:
        query = select(OrderORM).where(OrderORM.id == order_id)
        if user_id:
            query = query.where(OrderORM.user_id == user_id)
        
        result = await self._session.execute(query)
        orm_obj = result.scalar_one_or_none()
        return self._to_domain(orm_obj) if orm_obj else None

    async def get_by_user(self, user_id: UUID | None) -> list[Order]:
        result = await self._session.execute(
            select(OrderORM)
            .where(OrderORM.user_id == user_id)
            .order_by(OrderORM.created_at.desc())
        )
        return [self._to_domain(orm) for orm in result.scalars().all()]

    async def update(self, order: Order):
        orm_obj = self._to_orm(order)
        await self._session.merge(orm_obj)