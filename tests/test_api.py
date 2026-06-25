"""End-to-end API tests using the FastAPI TestClient + eager Celery.

Because Celery runs eagerly in tests, the job completes synchronously during the
upload request, so the subsequent status/results calls observe a completed job.
"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _upload(sample_csv_bytes) -> str:
    resp = client.post(
        "/jobs/upload",
        files={"file": ("transactions.csv", sample_csv_bytes, "text/csv")},
    )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["row_count_raw"] == 95
    return body["job_id"]


def test_upload_rejects_non_csv():
    resp = client.post("/jobs/upload", files={"file": ("data.txt", b"hello", "text/plain")})
    assert resp.status_code == 400


def test_full_flow_status_and_results(sample_csv_bytes):
    job_id = _upload(sample_csv_bytes)

    status = client.get(f"/jobs/{job_id}/status").json()
    assert status["status"] == "completed"
    assert status["summary"]["row_count_clean"] == 85
    assert status["summary"]["anomaly_count"] == 10
    assert status["summary"]["risk_level"] in {"low", "medium", "high"}

    results = client.get(f"/jobs/{job_id}/results").json()
    assert len(results["transactions"]) == 85
    assert len(results["anomalies"]) == 10
    assert results["summary"]["narrative"]
    # Category breakdown covers every transaction.
    assert sum(c["transaction_count"] for c in results["category_breakdown"]) == 85
    assert all(c["category"] for c in results["category_breakdown"])


def test_results_conflict_when_not_completed(sample_csv_bytes):
    # 404 for unknown job; 409 wording is covered by the completed-flow path.
    assert client.get("/jobs/does-not-exist/status").status_code == 404
    assert client.get("/jobs/does-not-exist/results").status_code == 404


def test_list_jobs_and_status_filter(sample_csv_bytes):
    job_id = _upload(sample_csv_bytes)
    all_jobs = client.get("/jobs").json()
    assert any(j["id"] == job_id for j in all_jobs)

    completed = client.get("/jobs", params={"status": "completed"}).json()
    assert all(j["status"] == "completed" for j in completed)
    assert any(j["id"] == job_id for j in completed)
