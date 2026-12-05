# Architecture evidence: audit events share the logical items database.
def record(payload):
    database.insert("audit", {"item_id": payload["id"]})
