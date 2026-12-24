from pydantic import BaseModel, Field


class ModelInfo(BaseModel):
    """Which model produced a result. Shown in every classification response."""
    provider: str = Field(description="Company that hosts the model, e.g. Anthropic")
    model_id: str = Field(description="Exact model identifier that was called")
    adapter: str = Field(description="'claude-vision' = live LLM call; 'demo' = no model was called")


class ClassificationResponse(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1, description="Model self-reported confidence. Not calibrated.")
    rationale: str
    disclaimer: str
    model: ModelInfo
    image_sha256: str
    filename: str | None


class ModelStatus(BaseModel):
    adapter: str
    provider: str
    model_id: str
    live_inference: bool
    task: str
    labels: list[str]
    limitations: list[str]
