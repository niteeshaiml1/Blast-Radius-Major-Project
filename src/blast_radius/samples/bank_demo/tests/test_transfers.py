from bank.api import handle_transfer
from bank.models.account import Account
from bank.models.user import User


def test_transfer_moves_money():
    a, b = Account("a", 100), Account("b", 0)
    assert handle_transfer(User("u"), a, b, 40) == 40
    assert (a.balance, b.balance) == (60, 40)
