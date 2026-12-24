import os

# Deterministic tests: no real model calls unless a test explicitly enables one.
os.environ["CLASSIFIER_BACKEND"] = "demo"
os.environ["ANTHROPIC_API_KEY"] = ""
