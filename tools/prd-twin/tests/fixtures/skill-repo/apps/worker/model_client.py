# Synthetic external language-model adapter. No endpoint or credentials.
TARGET_SYSTEM = "model"


def classify(prompt, job):
    return model_api.generate(TARGET_SYSTEM, prompt, job)
