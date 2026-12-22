from bank.utils import validate_amount


class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def deposit(self, amount):
        self.balance += validate_amount(amount)
        return self.balance

    def withdraw(self, amount):
        validate_amount(amount)
        if amount > self.balance:
            raise ValueError("insufficient funds")
        self.balance -= amount
        return self.balance
