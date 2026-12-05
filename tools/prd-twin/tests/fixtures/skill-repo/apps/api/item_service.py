# Architecture evidence: persist the order, then enqueue its ID in jobs.
def create(payload):
    database.insert("items", payload)
    database.insert("jobs", {"item_id": payload["id"]})
