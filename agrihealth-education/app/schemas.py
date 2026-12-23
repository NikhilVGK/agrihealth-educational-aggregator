from datetime import datetime
from pydantic import BaseModel, ConfigDict, HttpUrl, Field

class IngestRequest(BaseModel):
    url: HttpUrl

class ContentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    url: str
    description: str
    body_text: str
    content_hash: str
    created_at: datetime

class ClassificationResult(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)
    model_version: str
    disclaimer: str
