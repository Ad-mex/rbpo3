from uuid import UUID
from decimal import Decimal

class PaymentError(Exception):
    pass

class AccountError(PaymentError):
    def __init__(self, user_id):
        self.user_id = user_id
        message = f"User {user_id} doesn't have an account"
        super().__init__(message)

class InsufficientFundsError(PaymentError):
    def __init__(self, user_id: UUID, balance: Decimal, amount: Decimal):
        self.user_id = user_id
        self.balance = balance
        self.amount = amount
        message = f"User {user_id}: balance {balance}, required {amount}"
        super().__init__(message)