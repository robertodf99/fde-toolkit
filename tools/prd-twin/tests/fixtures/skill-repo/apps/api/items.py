# Synthetic router module; no runtime or credentials required.
from . import audit, item_service


def post_item(payload):
    item_service.create(payload)
    audit.record(payload)
