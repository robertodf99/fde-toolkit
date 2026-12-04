# Synthetic external language-model adapter. No endpoint or credentials.
def classify(prompt, job):
    return model_api.generate(prompt, job)
