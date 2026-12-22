from bank.utils import format_money


def monthly_report(account):
    lines = [f"Owner: {account.owner}", f"Balance: {format_money(account.balance)}"]
    return "\n".join(lines)
