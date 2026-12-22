"""Who is allowed to do what. Everything money-related goes through here."""

PERMISSIONS = {
    "customer": {"view_balance", "transfer", "apply_loan"},
    "teller": {"view_balance", "transfer", "apply_loan", "view_report"},
    "admin": {"view_balance", "transfer", "apply_loan", "view_report", "close_account"},
}


def is_authorized(user, action):
    return action in PERMISSIONS.get(user.role, set())


def require_permission(user, action):
    if not is_authorized(user, action):
        raise PermissionError(f"{user.name} may not {action}")
