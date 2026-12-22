from app.models import order
from app.services.user_service import create_user

def place_order(name):
    create_user(name)
    return order.Order(name)
