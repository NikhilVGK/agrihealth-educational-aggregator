from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    assert client.get("/health").json() == {"status": "ok"}

def test_rejects_non_image_upload():
    response = client.post("/api/v1/classify", files={"file": ("note.txt", b"hello", "text/plain")})
    assert response.status_code == 415

def test_classification_uses_demo_adapter():
    response = client.post("/api/v1/classify", files={"file": ("demo.png", b"not-a-real-image-but-adapter-test", "image/png")})
    assert response.status_code == 200
    assert response.json()["label"] == "unclassified_demo"
    assert "not a diagnosis" in response.json()["disclaimer"]

def test_content_source_host_must_be_allowlisted():
    response = client.post("/api/v1/content/ingest", json={"url": "https://not-allowed.invalid/page"})
    assert response.status_code == 403
