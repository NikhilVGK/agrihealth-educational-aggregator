import base64
import json
import re
from dataclasses import dataclass

import httpx
from fastapi import HTTPException

from app.config import settings

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"

LABELS = (
    "healthy_leaf",
    "suspected_leaf_spot_or_blight",
    "suspected_rust_or_mildew",
    "suspected_pest_damage",
    "not_a_plant_leaf",
    "unclear",
)

DISCLAIMER = (
    "Model output for triage and education only. It is not an agronomic, medical or veterinary "
    "diagnosis. Confirm any concern with a qualified agronomist or a laboratory test."
)

TASK = "Visual triage of a single plant-leaf photo into one of a fixed set of labels, with a short rationale."

LIMITATIONS = [
    "Labels ending in _suspected are visual impressions, not confirmed diagnoses.",
    "Confidence is the model's self-reported value and is not calibrated against test data.",
    "Images are sent to the model provider. Do not upload photos of people or sensitive locations.",
    "Accuracy has not been validated on a labelled agricultural dataset in this project.",
]

PROMPT = (
    "You are assisting with a plant-leaf photo triage tool. Look at the image and choose exactly one label "
    f"from this list: {', '.join(LABELS)}.\n"
    "Use 'unclear' if the image is too blurry, dark or partial to judge. Use 'not_a_plant_leaf' if the image "
    "does not show a plant leaf. Never state a disease as confirmed.\n"
    'Reply with only a JSON object: {"label": "<one label>", "confidence": <number from 0 to 1>, '
    '"rationale": "<one short sentence>"}. No other text.'
)


@dataclass(frozen=True)
class ModelIdentity:
    provider: str
    model_id: str
    adapter: str


def detect_image_type(data: bytes) -> str | None:
    """Identify JPEG, PNG or WEBP from file bytes. Ignores whatever the client claims."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def parse_model_output(text: str) -> dict:
    """Turn the model's reply into a validated result. Anything unexpected becomes 'unclear'."""
    unclear = {"label": "unclear", "confidence": 0.0, "rationale": "The model reply could not be parsed."}
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return unclear
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return unclear
    if not isinstance(data, dict) or data.get("label") not in LABELS:
        return unclear
    try:
        confidence = float(data.get("confidence", 0))
    except (TypeError, ValueError):
        confidence = 0.0
    return {
        "label": data["label"],
        "confidence": min(max(confidence, 0.0), 1.0),
        "rationale": str(data.get("rationale", ""))[:300],
    }


class ClaudeVisionClassifier:
    """Sends the image to Claude (vision input) and parses a structured label."""

    def __init__(self, api_key: str, model: str, transport: httpx.BaseTransport | None = None) -> None:
        self._api_key = api_key
        self._model = model
        self._transport = transport
        self.identity = ModelIdentity(provider="Anthropic", model_id=model, adapter="claude-vision")

    def predict(self, image: bytes, media_type: str) -> dict:
        payload = {
            "model": self._model,
            "max_tokens": 200,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": base64.b64encode(image).decode("ascii"),
                            },
                        },
                        {"type": "text", "text": PROMPT},
                    ],
                }
            ],
        }
        try:
            with httpx.Client(transport=self._transport, timeout=30) as client:
                response = client.post(
                    ANTHROPIC_URL,
                    headers={
                        "x-api-key": self._api_key,
                        "anthropic-version": ANTHROPIC_VERSION,
                        "content-type": "application/json",
                    },
                    json=payload,
                )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Model request failed: {type(exc).__name__}") from exc
        text = "".join(
            block.get("text", "")
            for block in response.json().get("content", [])
            if block.get("type") == "text"
        )
        return parse_model_output(text)


class DemoClassifier:
    """Used when no model is configured. Calls nothing and says so in the response."""

    def __init__(self) -> None:
        self.identity = ModelIdentity(provider="none", model_id="demo-adapter-0.1", adapter="demo")

    def predict(self, image: bytes, media_type: str) -> dict:
        return {
            "label": "unclassified_demo",
            "confidence": 0.0,
            "rationale": "Demo adapter: no model was called. Set ANTHROPIC_API_KEY to enable live classification.",
        }


def get_classifier(transport: httpx.BaseTransport | None = None):
    backend = settings.classifier_backend
    if backend == "demo":
        return DemoClassifier()
    if backend in {"auto", "claude"}:
        if settings.anthropic_api_key:
            return ClaudeVisionClassifier(settings.anthropic_api_key, settings.anthropic_model, transport)
        if backend == "claude":
            raise HTTPException(status_code=503, detail="Claude classifier selected but ANTHROPIC_API_KEY is not set")
        return DemoClassifier()
    raise HTTPException(status_code=503, detail=f"Unknown CLASSIFIER_BACKEND: {backend}")
