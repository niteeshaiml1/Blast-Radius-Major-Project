from bank.security.authorization import is_authorized
from bank.models.account import Account


def apply_loan(user, account: Account, amount):
    if not is_authorized(user, "apply_loan"):
        return "denied"
    account.deposit(amount)
    return "approved"
