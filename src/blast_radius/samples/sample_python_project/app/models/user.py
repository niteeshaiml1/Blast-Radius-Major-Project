from app.models.base import BaseModel
from app.utils import slugify

class User(BaseModel):
    def __init__(self, name):
        self.name = name
        self.slug = slugify(name)
