from bank.config import TRANSFER_LIMIT
from bank.security.authorization import require_permission
from bank.models.account import Account


def transfer(user, source: Account, target: Account, amount):
    require_permission(user, "transfer")
    if amount > TRANSFER_LIMIT:
        raise ValueError("over transfer limit")
    source.withdraw(amount)
    target.deposit(amount)
    return amount
