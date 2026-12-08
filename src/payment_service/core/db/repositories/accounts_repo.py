from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from src.payment_service.core.entities import Account
from src.payment_service.core.db import AccountsORM

class AccountsRepository:
    
    def __init__(self, session: AsyncSession):
        self._session = session

    def _to_domain(self, orm: AccountsORM) -> Account:
        return Account(
            user_id=orm.user_id,
            balance=orm.balance,
            currency=orm.currency
        )

    def _to_orm(self, account: Account) -> AccountsORM:
        return AccountsORM(
            user_id=account.user_id,
            balance=account.balance,
            currency=account.currency
        )
        
    async def add(self, account: Account):
        orm_obj = self._to_orm(account)
        self._session.add(orm_obj)
    
    async def get_by_user_id(self, user_id: UUID) -> Account | None:
        result = await self._session.execute(
            select(AccountsORM)
            .where(AccountsORM.user_id == user_id)
        )
        orm_obj = result.scalars().one_or_none()
        return self._to_domain(orm_obj) if orm_obj else None

    async def update(self, account: Account):
        orm_obj = self._to_orm(account)
        await self._session.merge(orm_obj)