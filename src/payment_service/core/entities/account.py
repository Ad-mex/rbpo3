from dataclasses import dataclass, field
from uuid import UUID
from decimal import Decimal

from src.payment_service.core import VALID_CURRENCIES

@dataclass
class Account:
    user_id: UUID
    balance: Decimal = field(default=Decimal(0))
    currency: str = field(default="USD")

    def get_current_balance(self) -> Decimal:
        return self.balance

    def deposit(self, amount: Decimal):
        self.balance += amount

    def change_currency(self, new_currency: str):
        if new_currency in VALID_CURRENCIES:
            self.currency = new_currency