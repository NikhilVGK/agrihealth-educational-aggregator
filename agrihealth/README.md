# AgriHealth Image Classification API

A portfolio backend for plant-leaf photo triage. A client uploads a leaf photo, the API sends it to a vision-capable LLM, and the response returns a label, a confidence value, a short rationale, and the exact model that produced the result.

> This is an engineering demo, not a diagnostic system. Results are triage suggestions for education and review. They are not agronomic, medical or veterinary diagnoses.

The educational content aggregator that was previously in this project now lives in the CourseConnect project.

## Model used

| Setting | Value |
|---|---|
| Provider | Anthropic |
| Model | `claude-sonnet-5-6` (set with `ANTHROPIC_MODEL`) |
| Input | Image (JPEG, PNG or WEBP) plus a fixed instruction |
| Output | JSON with `label`, `confidence` and `rationale`, validated by the server |
| Fallback | Without `ANTHROPIC_API_KEY`, a demo adapter runs and makes no model call |

Every classification response includes a `model` object so you can see which model was used:

```json
{
  "label": "suspected_rust_or_mildew",
  "confidence": 0.62,
  "rationale": "Orange pustules are visible on the underside of the leaf.",
  "disclaimer": "Model output for triage and education only. ...",
  "model": {"provider": "Anthropic", "model_id": "claude-sonnet-5-6", "adapter": "claude-vision"},
  "image_sha256": "…",
  "filename": "leaf.jpg"
}
```

`adapter` is `claude-vision` for a live model call and `demo` when no model was called. Check `GET /api/v1/model` to see the active model and its limits.

### Labels

`healthy_leaf`, `suspected_leaf_spot_or_blight`, `suspected_rust_or_mildew`, `suspected_pest_damage`, `not_a_plant_leaf`, `unclear`

The model is instructed to return `unclear` for blurry or partial photos and `not_a_plant_leaf` for other images. Any reply that is not valid JSON or uses a label outside this list is converted to `unclear`, so the API never returns an unvalidated label.

### Limitations

- Confidence is the model's self-reported value. It is not calibrated against labelled test data.
- Accuracy has not been validated on an agricultural dataset in this project.
- Images are sent to the model provider. Do not upload photos of people or sensitive locations.

## Features

- Upload validation by file content (magic bytes), not by the client's declared type.
- Size limit (default 5 MB), empty-file check, and a clear error when the model is unavailable.
- Model calls run off the event loop, so slow responses do not block other requests.
- Model failures return `502` rather than a made-up result.
- `GET /api/v1/model` shows the active model, labels and limitations.
- Tests run without a network connection or API key, using a mocked model API.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then add your ANTHROPIC_API_KEY
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

Without an API key, `CLASSIFIER_BACKEND=auto` uses the demo adapter. Set `CLASSIFIER_BACKEND=claude` to fail with `503` instead of falling back.

## Example API usage

Check the active model:

```bash
curl http://localhost:8000/api/v1/model
```

Classify a leaf photo:

```bash
curl -X POST http://localhost:8000/api/v1/classify \
  -F "file=@sample-leaf.jpg"
```

## Testing

```bash
pytest -q
```

The tests cover upload validation, the demo adapter, Claude request format, parsing and clamping of model replies, backend selection, and error handling. They do not call the real Anthropic API.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CLASSIFIER_BACKEND` | `auto` | `auto`, `claude` or `demo` |
| `ANTHROPIC_API_KEY` | empty | Enables live classification |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-6` | Model identifier sent to the API |
| `MAX_IMAGE_BYTES` | `5242880` | Upload size limit |

Never commit `.env` or real API keys.

## Production next steps

Add authentication and rate limits, store results with an audit trail, validate the model on a labelled dataset with reported accuracy, add request logging and metrics, and review the provider's data-handling terms with your legal team before handling real farm or patient photos.
