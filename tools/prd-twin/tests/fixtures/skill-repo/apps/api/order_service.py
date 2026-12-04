# Architecture evidence: persist the order, then enqueue its ID in jobs.
def create(payload):
    database.insert("orders", payload)
    database.insert("jobs", {"order_id": payload["id"]})
