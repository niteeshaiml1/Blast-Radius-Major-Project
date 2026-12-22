from app.services import billing

def notify(x):
    return billing.charge if x else None
