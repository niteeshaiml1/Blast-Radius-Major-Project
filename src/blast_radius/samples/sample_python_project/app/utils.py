"""Central utility module: many dependents (high FAN-IN)."""
def slugify(text):
    return text.lower().replace(" ", "-")
