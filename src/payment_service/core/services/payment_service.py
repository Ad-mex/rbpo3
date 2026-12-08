from uuid import UUID
from decimal import Decimal
from datetime import datetime

from src.payment_service.core.db import AccountsRepository
from src.payment_service.core.entities import Account, OutboxEvent, PaymentStatus

class PaymentService:
    """Makes an account by user_id and tries to pay for the order"""

    def __init__(self, accounts_repo: AccountsRepository):
        self._accounts_repo = accounts_repo

    async def create_account(self, user_id: UUID):
        existing = await self._accounts_repo.get_by_user_id(user_id)
        if existing is None:
            account = Account(user_id)
            await self._accounts_repo.add(account)

    async def pay_for_order(
        self,
        order_id: UUID,
        user_id: UUID,
        amount: Decimal,
        description: str,
        created_at: datetime
    ) -> OutboxEvent:
        account = await self._accounts_repo.get_by_user_id(user_id)
        if account is None:
            return OutboxEvent(
                aggregate_id=order_id,
                payment_result=PaymentStatus.FAIL,
                event_type="order.payment_fail",
                payload={
                    "payment_result": PaymentStatus.FAIL.name,
                    "reason": f"User {user_id} doesn't have an account",
                    "order_id": str(order_id),
                    "user_id": str(user_id),
                    "event_type": "order.payment_fail",
                    "amount": str(amount),
                    "description": description,
                    "created_at": created_at.isoformat()
                }
            )

        if account.balance < amount:
            return OutboxEvent(
                aggregate_id=order_id,
                payment_result=PaymentStatus.FAIL,
                event_type="order.payment_fail",
                payload={
                    "payment_result": PaymentStatus.FAIL.name,
                    "reason": f"User {user_id}: balance {account.balance}, required {amount}",
                    "order_id": str(order_id),
                    "user_id": str(user_id),
                    "event_type": "order.payment_fail",
                    "amount": str(amount),
                    "description": description,
                    "created_at": created_at.isoformat()
                }
            )

        account.balance -= amount   # paying for the order
        await self._accounts_repo.update(account)   # updating the account balance

        return OutboxEvent(
            aggregate_id=order_id,
            payment_result=PaymentStatus.SUCCESS,
            event_type="order.payment_success",
            payload={
                "payment_result": PaymentStatus.SUCCESS.name,
                "event_type": "order.payment_success",
                "order_id": str(order_id),
                "user_id": str(user_id),
                "amount": str(amount),
                "description": description,
                "created_at": created_at.isoformat()
            }
        )



        