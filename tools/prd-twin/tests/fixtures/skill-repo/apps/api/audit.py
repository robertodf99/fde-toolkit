# Architecture evidence: audit events share the logical orders database.
def record(payload):
    database.insert("audit", {"order_id": payload["id"]})
