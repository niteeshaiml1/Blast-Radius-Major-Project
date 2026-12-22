from bank.security.authorization import require_permission
from bank.utils import format_money


def get_balance(user, account):
    require_permission(user, "view_balance")
    return format_money(account.balance)
