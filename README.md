# agrihealth-educational-aggregator
Image classification gateway and educational content aggregation APIs
# AgriHealth & Educational Content Aggregator APIs

A portfolio backend demonstrating two related service patterns: (1) an image-inference gateway for agricultural/health-oriented image classification workflows, and (2) an educational content aggregator that extracts, normalizes, deduplicates, and exposes structured content.

> This project is an engineering demo, not a medical diagnostic system. The classifier is a pluggable mock adapter until a real, appropriately validated model is supplied. The included scraper works only with explicitly configured public source URLs and should respect each site's terms, robots policy, and rate limits.

## Architecture

```mermaid
flowchart LR
  Client --> API[FastAPI Gateway]
  API --> ImageSvc[Image Classification Service]
  ImageSvc --> Model[Model adapter: demo / custom model]
  API --> ContentSvc[Content ingestion service]
  ContentSvc --> Extract[BeautifulSoup extractor]
  Extract --> Normalize[Normalization + deduplication]
  Normalize --> DB[(SQLite / PostgreSQL-ready repository)]
  API --> DB
```

## Features

### Image classification gateway
- Validates image upload type and size.
- Computes SHA-256 content hash for traceability.
- Routes to a replaceable model adapter.
- Returns structured class label, confidence, model version, and disclaimer.
- Uses a deterministic demo adapter by default; no diagnosis or real prediction is claimed.

### Educational content aggregator
- Fetches configured public HTML pages with explicit timeouts and a descriptive user agent.
- Extracts title, description, canonical URL, and readable text with BeautifulSoup.
- Normalizes whitespace and URLs, then deduplicates by canonical URL/content hash.
- Stores records and exposes list/search/retrieve endpoints.
- Includes safeguards: restricted schemes, bounded page size, timeout, and source allowlist.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Docs: http://localhost:8000/docs

Set `ALLOWED_SOURCE_HOSTS` to a comma-separated allowlist before using the scrape endpoint, for example `example.com,docs.python.org`. Avoid scraping sites without permission.

## Example API usage

Upload an image:

```bash
curl -X POST http://localhost:8000/api/v1/classify \
  -F "file=@sample.jpg"
```

Ingest a permitted public page:

```bash
curl -X POST http://localhost:8000/api/v1/content/ingest \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://docs.python.org/3/"}'
```

## Testing

```bash
pytest -q
```

## Production extensions

Add a real model artifact with model cards and measured validation, object storage for uploads, asynchronous inference workers, authentication, rate limiting, content licensing/provenance, structured logging, metrics, and database migrations before production use.
