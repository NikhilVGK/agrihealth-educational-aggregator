import base64

import httpx
from fastapi.testclient import TestClient

from app import main
from app.classifier import ClaudeVisionClassifier, DISCLAIMER
from app.config import settings

client = TestClient(main.app)

# A valid 1x1 PNG, so magic-byte detection sees a real image.
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_rejects_non_image_upload_even_when_claimed_as_png():
    response = client.post("/api/v1/classify", files={"file": ("fake.png", b"hello", "image/png")})
    assert response.status_code == 415


def test_rejects_empty_upload():
    response = client.post("/api/v1/classify", files={"file": ("empty.png", b"", "image/png")})
    assert response.status_code == 400


def test_rejects_oversized_upload(monkeypatch):
    monkeypatch.setattr(settings, "max_image_bytes", 10)
    response = client.post("/api/v1/classify", files={"file": ("big.png", PNG_1X1 + b"0" * 20, "image/png")})
    assert response.status_code == 413


def test_demo_classification_reports_demo_model():
    response = client.post("/api/v1/classify", files={"file": ("leaf.png", PNG_1X1, "image/png")})
    body = response.json()
    assert response.status_code == 200
    assert body["label"] == "unclassified_demo"
    assert body["model"]["adapter"] == "demo"
    assert body["disclaimer"] == DISCLAIMER


def test_model_endpoint_reports_active_model():
    body = client.get("/api/v1/model").json()
    assert body["adapter"] == "demo"
    assert body["live_inference"] is False
    assert "not_a_plant_leaf" in body["labels"]


def test_classification_shows_claude_model_when_called(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content.decode()
        seen["key"] = request.headers["x-api-key"]
        return httpx.Response(200, json={"content": [{"type": "text", "text":
            '{"label": "suspected_rust_or_mildew", "confidence": 0.62, "rationale": "Orange pustules on the underside."}'}]})

    classifier = ClaudeVisionClassifier("test-key", "claude-sonnet-5-6", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(main, "get_classifier", lambda: classifier)
    response = client.post("/api/v1/classify", files={"file": ("leaf.png", PNG_1X1, "image/png")})
    body = response.json()
    assert response.status_code == 200
    assert body["label"] == "suspected_rust_or_mildew"
    assert body["confidence"] == 0.62
    assert body["model"] == {"provider": "Anthropic", "model_id": "claude-sonnet-5-6", "adapter": "claude-vision"}
    assert seen["key"] == "test-key"
    assert '"model":"claude-sonnet-5-6"' in seen["body"]
    assert '"type":"image"' in seen["body"] and '"media_type":"image/png"' in seen["body"]


def test_claude_failure_returns_502_not_a_fake_result(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    classifier = ClaudeVisionClassifier("test-key", "claude-sonnet-5-6", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(main, "get_classifier", lambda: classifier)
    response = client.post("/api/v1/classify", files={"file": ("leaf.png", PNG_1X1, "image/png")})
    assert response.status_code == 502
