from bank.security.authorization import require_permission


def close_account(user, account):
    require_permission(user, "close_account")
    account.balance = 0
    return True
