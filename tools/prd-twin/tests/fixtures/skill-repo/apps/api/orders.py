# Synthetic router module; no runtime or credentials required.
from . import audit, order_service


def post_order(payload):
    order_service.create(payload)
    audit.record(payload)
