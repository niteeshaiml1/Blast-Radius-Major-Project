"""Shared helpers."""


def format_money(amount):
    return f"${amount:,.2f}"


def validate_amount(amount):
    if amount <= 0:
        raise ValueError("amount must be positive")
    return amount
