# Synthetic consumer adapter: claim, enrich and acknowledge table-queue work.
from . import enrichment


def consume():
    job = database.claim("jobs")
    enrichment.process(job)
    database.ack("jobs", job)
