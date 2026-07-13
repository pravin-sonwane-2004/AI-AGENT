import os
from groq import Groq

# Initialise client with your key
client = Groq(api_key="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")

# Fetch and print all active model IDs
models = client.models.list()
for model in models.data:
    print(model.id)
