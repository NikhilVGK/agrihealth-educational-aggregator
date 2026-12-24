import hashlib

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.classifier import DISCLAIMER, LABELS, LIMITATIONS, TASK, detect_image_type, get_classifier
from app.config import settings
from app.schemas import ClassificationResponse, ModelStatus

app = FastAPI(
    title="AgriHealth Image Classification API",
    version="1.1.0",
    description="Plant-leaf photo triage. Returns a label, confidence, rationale and the model that produced it.",
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/model", response_model=ModelStatus)
def model_status():
    """Shows which model is active and whether it makes live calls."""
    classifier = get_classifier()
    identity = classifier.identity
    return ModelStatus(
        adapter=identity.adapter,
        provider=identity.provider,
        model_id=identity.model_id,
        live_inference=identity.adapter != "demo",
        task=TASK,
        labels=list(LABELS),
        limitations=LIMITATIONS,
    )


@app.post("/api/v1/classify", response_model=ClassificationResponse)
async def classify_image(file: UploadFile = File(...)):
    raw = await file.read(settings.max_image_bytes + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image is empty")
    if len(raw) > settings.max_image_bytes:
        raise HTTPException(status_code=413, detail="Image exceeds configured size limit")
    media_type = detect_image_type(raw)
    if media_type is None:
        raise HTTPException(status_code=415, detail="Supported image types: JPEG, PNG, WEBP")

    classifier = get_classifier()
    # The model call is blocking I/O, so run it off the event loop.
    result = await run_in_threadpool(classifier.predict, raw, media_type)
    identity = classifier.identity
    return ClassificationResponse(
        label=result["label"],
        confidence=result["confidence"],
        rationale=result["rationale"],
        disclaimer=DISCLAIMER,
        model={"provider": identity.provider, "model_id": identity.model_id, "adapter": identity.adapter},
        image_sha256=hashlib.sha256(raw).hexdigest(),
        filename=file.filename,
    )
