from bank.services.transfers import transfer
from bank.services.balance import get_balance
from bank.services.loans import apply_loan
from bank.services.reports import monthly_report
from bank.admin import close_account


def handle_transfer(user, src, dst, amount):
    return transfer(user, src, dst, amount)


def handle_balance(user, account):
    return get_balance(user, account)


def handle_loan(user, account, amount):
    return apply_loan(user, account, amount)


def handle_report(account):
    return monthly_report(account)


def handle_close(user, account):
    return close_account(user, account)
