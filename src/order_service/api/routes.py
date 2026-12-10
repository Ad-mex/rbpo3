"""
Routes: HTTP → domain. APIRouter is connected in app through orders_router.
"""
from decimal import Decimal
from typing import AsyncGenerator
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.common.auth import get_current_user_id
from src.order_service.core.db import async_session_factory
from src.order_service.core.db import OrderRepository, OutboxRepository
from src.order_service.core.services import OrderService


router = APIRouter(tags=["orders"])


class CreateOrderBody(BaseModel):
    amount: Decimal = Field(..., gt=0)
    description: str = Field(..., min_length=1, max_length=500)


class OrderCreatedResponse(BaseModel):
    order_id: UUID
    user_id: UUID
    amount: str
    description: str


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session


@router.post(
    "/orders",
    response_model=OrderCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_order(
    body: CreateOrderBody,
    session: AsyncSession = Depends(get_session),
    current_user_id: UUID = Depends(get_current_user_id),
) -> OrderCreatedResponse:
    order_service = OrderService()
    order_repo = OrderRepository(session)
    outbox_repo = OutboxRepository(session)
    order, outbox_event = order_service.create_order(
        user_id=current_user_id,
        amount=body.amount,
        description=body.description,
    )

    try:
        await order_repo.add(order)
        await outbox_repo.add(outbox_event)
        await session.commit()
    except Exception:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save order",
        )
    return OrderCreatedResponse(
        order_id=order.id,
        user_id=order.user_id,
        amount=str(order.amount),
        description=order.description,
    )