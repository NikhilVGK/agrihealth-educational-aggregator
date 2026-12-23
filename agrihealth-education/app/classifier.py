from typing import Protocol

class ImageClassifier(Protocol):
    def predict(self, image_bytes: bytes) -> dict: ...

class DemoClassifier:
    """Deterministic placeholder adapter; replace with a validated model implementation."""
    def predict(self, image_bytes: bytes) -> dict:
        # Not a model inference: neutral output makes the integration boundary testable.
        return {
            "label": "unclassified_demo",
            "confidence": 0.0,
            "model_version": "demo-adapter-0.1",
            "disclaimer": "Demo adapter only. This result is not a diagnosis or a real image prediction."
        }

def get_classifier() -> ImageClassifier:
    return DemoClassifier()
