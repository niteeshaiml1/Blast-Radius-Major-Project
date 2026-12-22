from app.models.base import BaseModel
from app.models.user import User

class Order(BaseModel):
    def __init__(self, user_name):
        self.user = User(user_name)
