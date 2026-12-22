# Circular dependency with notifications
from app.services import notifications

def charge(x):
    return notifications.notify(x)
