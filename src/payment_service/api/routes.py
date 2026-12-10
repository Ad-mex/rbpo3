"""
Routes: HTTP → domain. APIRouter is connected in app through payments_router.
"""
from decimal import Decimal
from typing import AsyncGenerator
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field   # pydantic checks types (convenient for FastAPI)
from sqlalchemy.ext.asyncio import AsyncSession

from src.common.auth import get_current_user_id
from src.payment_service.core.db import async_session_factory
from src.payment_service.core.db import AccountsRepository
from src.payment_service.core.services import PaymentService


router = APIRouter(tags=["payments"])


class CreateAccountBody(BaseModel):
    currency: str = Field(default="USD", min_length=1, max_length=10)


class DepositAccountBody(BaseModel):
    amount: Decimal = Field(..., gt=0)

class AccountResponse(BaseModel):
    user_id: UUID
    balance: Decimal
    currency: str


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session

# create an account
@router.post(
    "/payments/create_account",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_account(
    body: CreateAccountBody,
    session: AsyncSession = Depends(get_session),
    current_user_id: UUID = Depends(get_current_user_id),
) -> AccountResponse:
    accounts_repo = AccountsRepository(session)
    payment_service = PaymentService(accounts_repo)

    await payment_service.create_account(current_user_id)

    account = await accounts_repo.get_by_user_id(current_user_id)
    if account is None:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create account",
        )
    if account.currency != body.currency:
        account.change_currency(body.currency)
        await accounts_repo.update(account)

    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise HTTPException(
            detail="Could not save account",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return AccountResponse(
        user_id=account.user_id,
        balance=account.balance,
        currency=account.currency,
    )


# deposit to an account
@router.post(
    "/payments/deposit_account",
    response_model=AccountResponse,
    status_code=status.HTTP_200_OK,
)
async def deposit_account(
    body: DepositAccountBody,
    session: AsyncSession = Depends(get_session),
    current_user_id: UUID = Depends(get_current_user_id),
) -> AccountResponse:
    accounts_repo = AccountsRepository(session)
    account = await accounts_repo.get_by_user_id(current_user_id)

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Account for user {current_user_id} not found",
        )

    account.deposit(body.amount)
    await accounts_repo.update(account)

    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not deposit to account",
        )

    return AccountResponse(
        user_id=account.user_id,
        balance=account.balance,
        currency=account.currency,
    )