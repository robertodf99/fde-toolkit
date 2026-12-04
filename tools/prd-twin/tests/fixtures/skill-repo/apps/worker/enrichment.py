# Architecture evidence only; these stubs are never executed.
from pathlib import Path
from . import model_client


def process(job):
    prompt = Path("prompts/classify.md").read_text()
    result = model_client.classify(prompt, job)
    database.update("orders", job["order_id"], result)
