# AI-Powered Transaction Processing Pipeline

A backend that ingests a dirty transactions CSV, processes it **asynchronously**
through a job queue, uses an **LLM** to classify uncategorised transactions and
write a narrative summary, flags anomalies, and serves the results through a
**polling API**.

The entire stack — API, worker, Redis, PostgreSQL — starts with a single
`docker compose up`. **No manual setup, and no API key required**: when no LLM key
is configured the pipeline transparently uses a deterministic, offline engine, so
it always produces a complete result.

## 🎥 Demo & Diagram

- **3-minute technical walkthrough (video):** https://1drv.ms/v/c/8cfd3edcb7cbbffa/IQDD0-EGd9DGSb0O6LOKSuRKAdk6Dj1V27wqfWjZ2ZYYsRI?e=ZYynt4
- **High-level architecture diagram:** https://1drv.ms/i/c/8cfd3edcb7cbbffa/IQAkFCejQFWFSY0iHg998jz2ASgtnohzpQ24bJHY5g1qfI0?e=GAhoSt

---

## TL;DR — run it

```bash
docker compose up --build
# then, in another terminal:
curl -F "file=@sample_data/transactions.csv" http://localhost:8000/jobs/upload
```

Use the returned `job_id` to poll `GET /jobs/{job_id}/status` until `completed`,
then `GET /jobs/{job_id}/results`. Interactive API docs: http://localhost:8000/docs

---

## Architecture

```
                          ┌─────────────────────────────────────────────┐
   client ──upload CSV──▶ │  FastAPI (api)                              │
                          │   routes → CsvValidator → JobService        │
                          │     1. validate CSV                         │
                          │     2. INSERT Job(status=pending) ──────────┼──▶ ┌────────────┐
                          │     3. write raw CSV to shared volume       │    │ PostgreSQL │
                          │     4. enqueue process_job(job_id) ─────┐   │    └────────────┘
                          │   ◀── 202 {job_id, status:pending}      │   │          ▲
                          └─────────────────────────────────────────┼───┘          │
                                                                     ▼              │ persist
   client ──poll status──▶ GET /jobs/{id}/status            ┌──────────────┐        │ txns +
   client ──get results─▶ GET /jobs/{id}/results            │ Redis (broker)│       │ summary
                          (read from PostgreSQL)            └──────────────┘        │
                                                                     │              │
                                                                     ▼              │
                          ┌──────────────────────────────────────────────────────┐ │
                          │  Celery worker — process_job                          │ │
                          │   PipelineRunner on the shared volume's CSV:          │ │
                          │     (a) DataCleaner       → normalise, dedupe         │ │
                          │     (b) AnomalyDetector   → outliers + USD-domestic   │ │
                          │     (c) TransactionClassifier → batched LLM           │─┘
                          │     (d) NarrativeSummarizer   → single LLM call       │
                          │   LLMClient ──┬── GroqLLMClient (qwen/qwen3-32b)       │
                          │               └── DeterministicLLMClient (fallback)   │
                          └──────────────────────────────────────────────────────┘
```

A visual version (draw.io) is in [`docs/architecture.drawio`](docs/architecture.drawio).

### Why these choices
- **FastAPI** — async-friendly, automatic OpenAPI docs at `/docs`, minimal boilerplate; a natural fit for an upload + polling API.
- **Celery + Redis** — the production-standard queue, with first-class **retry + exponential backoff** (required by §5e).
- **PostgreSQL + SQLAlchemy 2.0** — relational data with a clean ORM; `JSONB` for the summary's `top_merchants`.
- **Groq (`qwen/qwen3-32b`)** — fast, generous free tier, OpenAI-compatible. A **deterministic fallback** behind the same `LLMClient` interface guarantees the system runs with zero keys.
- **Repository + thin-service layering, dataclass pipeline core** — see [Design notes](#design-notes--solid).

---

## API

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/jobs/upload` | Upload a CSV. Validates, creates a `pending` Job, enqueues processing, returns `job_id` immediately (HTTP 202). |
| `GET` | `/jobs/{job_id}/status` | `pending` / `processing` / `completed` / `failed`. When completed, includes high-level `summary` stats. |
| `GET` | `/jobs/{job_id}/results` | Full output: cleaned transactions, flagged anomalies, per-category spend breakdown, narrative summary. (409 until completed.) |
| `GET` | `/jobs?status=` | List all jobs (id, filename, status, row counts, created_at); optional `status` filter. |
| `GET` | `/health` | Liveness probe. |

### Example requests

**Upload**
```bash
curl -X POST http://localhost:8000/jobs/upload \
     -F "file=@sample_data/transactions.csv"
# {"job_id":"<uuid>","status":"pending","filename":"transactions.csv","row_count_raw":95}
```

**Status**
```bash
curl http://localhost:8000/jobs/<job_id>/status
# {
#   "job_id":"<uuid>","status":"completed","error_message":null,
#   "summary":{"row_count_raw":95,"row_count_clean":85,"anomaly_count":10,
#              "risk_level":"high","total_spend_inr":1339923.0,
#              "total_spend_usd":74185.14,"llm_failed":false}
# }
```

**Results**
```bash
curl http://localhost:8000/jobs/<job_id>/results
# {
#   "job_id":"<uuid>","status":"completed","row_count_raw":95,"row_count_clean":85,
#   "transactions":[ ... 85 cleaned txns ... ],
#   "anomalies":[ ... 10 flagged txns with anomaly_reason ... ],
#   "category_breakdown":[{"category":"Travel","total_spend":481820.6,"transaction_count":17}, ...],
#   "summary":{"total_spend_inr":1339923.0,"total_spend_usd":74185.14,
#              "top_merchants":[{"merchant":"IRCTC","total_spend":"450697.69"}, ...],
#              "anomaly_count":10,"narrative":"...","risk_level":"high","llm_failed":false}
# }
```

**List / filter**
```bash
curl http://localhost:8000/jobs
curl "http://localhost:8000/jobs?status=completed"
```

---

## The processing pipeline (worker, in order)

| Step | What happens |
|------|--------------|
| **(a) Clean** | Dates → ISO 8601 (handles `DD-MM-YYYY`, `YYYY/MM/DD`, `YYYY-MM-DD`); strip `$`/commas from amounts; uppercase status & currency; blank category → `Uncategorised`; **remove exact-duplicate rows**. |
| **(b) Anomaly detection** | Flag `amount > 3 ×` the account's median (statistical outlier). Flag `currency = USD` for a domestic-only merchant (Swiggy, Ola, IRCTC, Zomato, …). A row can carry both reasons. |
| **(c) LLM classify** | Rows whose category was originally blank are **batched** (one LLM call per batch, never per row) and assigned one of 8 categories. |
| **(d) LLM summary** | A **single** LLM call produces the narrative + risk level; factual figures (totals, top merchants, anomaly count) are computed in code for accuracy. |
| **(e) Retry** | Each LLM call retries 3× with exponential backoff. On exhaustion the batch is marked `llm_failed` and processing **continues** — the job is never failed by an LLM error. |

On the provided sample this yields **95 → 85 rows** (10 duplicates removed) and
**10 anomalies** (5 large outliers + 5 USD-for-domestic-merchant rows).

---

## Using the real LLM (Groq, optional)

The system runs fully without a key (deterministic fallback). To use Groq:

1. Get a free key at https://console.groq.com/keys
2. Create a `.env` next to `docker-compose.yml`:
   ```env
   GROQ_API_KEY=gsk_your_key_here
   GROQ_MODEL=qwen/qwen3-32b
   ```
3. `docker compose up --build`. Compose picks up `.env` automatically; the factory
   now returns the Groq client. `llm_failed` in the output tells you whether the
   real LLM calls succeeded.

All tunables are in [`.env.example`](.env.example).

---

## Local development (without Docker)

```bash
python -m venv .venv && .venv/Scripts/activate      # Windows
# source .venv/bin/activate                          # macOS/Linux
pip install -r requirements.txt

# Run the test suite (SQLite + Celery eager mode; no Postgres/Redis/network needed)
pytest -q                                            # 40 tests
```

To run the API locally against SQLite with synchronous processing:
```bash
DATABASE_URL="sqlite:///./dev.db" UPLOAD_DIR="./_uploads" CELERY_TASK_ALWAYS_EAGER=true \
  uvicorn app.main:app --reload
```

---

## Data model

- **Job** — `id, filename, status, row_count_raw, row_count_clean, created_at, completed_at, error_message`
- **Transaction** — `id, job_id, txn_id, date, merchant, amount, currency, status, category, account_id, notes, is_anomaly, anomaly_reason, llm_category, llm_raw_response, llm_failed`
- **JobSummary** — `id, job_id, total_spend_inr, total_spend_usd, top_merchants (JSONB), anomaly_count, narrative, risk_level, llm_failed`

---

## Design notes / SOLID

- **SRP** — each pipeline step is one focused class; routes are thin; persistence lives only in repositories; file I/O only in `FileStorage`.
- **DIP / OCP / LSP** — the pipeline depends on the `LLMClient` interface; `GroqLLMClient` and `DeterministicLLMClient` are interchangeable, selected by a factory. Adding a provider needs no pipeline change.
- **Testability** — the pipeline core operates on plain dataclasses, so the whole flow is verified deterministically with **no DB, network, or Docker** (`tests/test_pipeline_integration.py`).
- **Schema bootstrap** — tables are auto-created at startup (idempotent). Alembic would replace this in production.

---

## Bottlenecks & scale (where this breaks at 100×)

- **Whole file in memory / one task per file** — a single worker processes an entire CSV in RAM. Large files or bursts → memory pressure and head-of-line blocking. *Next:* stream/chunk rows and fan out per-chunk subtasks (Celery `chord`); use `COPY`/bulk upserts.
- **DB connection pool** — every API request and worker task opens a session; at 100× the Postgres connection limit is the first wall. *Next:* PgBouncer, tuned pool sizes, read replicas for the read-heavy polling endpoints.
- **Local volume for uploads** — a shared Docker volume doesn't scale horizontally. *Next:* object storage (S3/GCS) with presigned uploads.
- **LLM rate limits & latency** — synchronous batched calls dominate wall-clock and hit free-tier limits. *Next:* a dedicated LLM queue with concurrency caps, response caching, and smaller/cheaper models for classification.
- **Polling** — many clients polling status is wasteful. *Next:* webhooks or SSE/WebSocket push.
- **Stuck jobs** — if a worker dies mid-task a job can linger in `processing`. *Next:* visibility timeouts + a reaper, and `task_acks_late` (already enabled) for redelivery.

---

## Project layout

```
app/
  api/            routes (thin) + presenters + deps
  services/       CsvValidator, JobService, FileStorage
  repositories/   Job / Transaction / Summary data access
  pipeline/       cleaner, anomaly_detector, classifier, summarizer, runner, types
  llm/            LLMClient interface, Groq + deterministic clients, retry, factory
  models/         SQLAlchemy ORM
  schemas/        Pydantic DTOs
  tasks/          Celery app + process_job
  domain/         enums, constants
tests/            40 tests (unit + integration + API)
docker/           Dockerfile
docs/             architecture.drawio
docker-compose.yml  .env.example  requirements.txt
```
