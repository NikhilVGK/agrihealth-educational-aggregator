import hashlib
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, engine, get_db
from app.models import ContentItem
from app.schemas import ContentRead, IngestRequest
from app.classifier import get_classifier
from app.ingestion import extract_page

Base.metadata.create_all(bind=engine)
app = FastAPI(title="AgriHealth & Education Services API", version="1.0.0")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/v1/classify")
async def classify_image(file: UploadFile = File(...)):
    allowed = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed:
        raise HTTPException(status_code=415, detail="Supported image types: JPEG, PNG, WEBP")
    raw = await file.read(settings.max_image_bytes + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image is empty")
    if len(raw) > settings.max_image_bytes:
        raise HTTPException(status_code=413, detail="Image exceeds configured size limit")
    result = get_classifier().predict(raw)
    return {**result, "image_sha256": hashlib.sha256(raw).hexdigest(), "filename": file.filename}

@app.post("/api/v1/content/ingest", response_model=ContentRead, status_code=status.HTTP_201_CREATED)
def ingest_content(payload: IngestRequest, db: Session = Depends(get_db)):
    extracted = extract_page(str(payload.url))
    existing = db.scalar(select(ContentItem).where(ContentItem.url == extracted["url"]))
    if existing:
        for key, value in extracted.items():
            setattr(existing, key, value)
        db.commit()
        db.refresh(existing)
        return existing
    duplicate = db.scalar(select(ContentItem).where(ContentItem.content_hash == extracted["content_hash"]))
    if duplicate:
        raise HTTPException(status_code=409, detail=f"Duplicate content already stored as item {duplicate.id}")
    item = ContentItem(**extracted)
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Content URL already exists")
    return item

@app.get("/api/v1/content", response_model=list[ContentRead])
def list_content(q: str | None = None, limit: int = 30, db: Session = Depends(get_db)):
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    stmt = select(ContentItem).order_by(ContentItem.id.desc()).limit(limit)
    if q:
        term = f"%{q}%"
        stmt = select(ContentItem).where(or_(ContentItem.title.ilike(term), ContentItem.body_text.ilike(term))).order_by(ContentItem.id.desc()).limit(limit)
    return list(db.scalars(stmt))

@app.get("/api/v1/content/{item_id}", response_model=ContentRead)
def get_content(item_id: int, db: Session = Depends(get_db)):
    item = db.get(ContentItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Content item not found")
    return item
