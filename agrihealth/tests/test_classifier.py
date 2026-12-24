import pytest
from fastapi import HTTPException

from app import classifier
from app.classifier import detect_image_type, get_classifier, parse_model_output
from app.config import settings


def test_detects_real_image_types_by_bytes():
    assert detect_image_type(b"\xff\xd8\xff\xe0rest") == "image/jpeg"
    assert detect_image_type(b"\x89PNG\r\n\x1a\nrest") == "image/png"
    assert detect_image_type(b"RIFF\x00\x00\x00\x00WEBPrest") == "image/webp"
    assert detect_image_type(b"GIF89a") is None


def test_valid_model_json_is_parsed():
    result = parse_model_output('Here you go: {"label": "healthy_leaf", "confidence": 0.9, "rationale": "Even green."}')
    assert result == {"label": "healthy_leaf", "confidence": 0.9, "rationale": "Even green."}


def test_unknown_label_becomes_unclear():
    assert parse_model_output('{"label": "cancer", "confidence": 1}')["label"] == "unclear"


def test_non_json_becomes_unclear():
    assert parse_model_output("I think it is probably fine")["label"] == "unclear"


def test_confidence_is_clamped_to_zero_one():
    assert parse_model_output('{"label": "healthy_leaf", "confidence": 7}')["confidence"] == 1.0
    assert parse_model_output('{"label": "healthy_leaf", "confidence": "high"}')["confidence"] == 0.0


def test_auto_uses_demo_without_key(monkeypatch):
    monkeypatch.setattr(settings, "classifier_backend", "auto")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert get_classifier().identity.adapter == "demo"


def test_auto_uses_claude_with_key(monkeypatch):
    monkeypatch.setattr(settings, "classifier_backend", "auto")
    monkeypatch.setattr(settings, "anthropic_api_key", "k")
    assert get_classifier().identity.adapter == "claude-vision"


def test_claude_backend_without_key_is_503(monkeypatch):
    monkeypatch.setattr(settings, "classifier_backend", "claude")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with pytest.raises(HTTPException) as exc:
        get_classifier()
    assert exc.value.status_code == 503
