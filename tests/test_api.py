"""Integration tests for PulseLens AI FastAPI endpoints."""

from __future__ import annotations

import io

import pandas as pd
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_client() -> TestClient:
    settings = Settings(default_mode="offline", default_provider="gemini")
    return TestClient(create_app(settings))


class TestSystemAndModeEndpoints:
    def test_health(self) -> None:
        client = _make_client()
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["app"] == "PulseLens AI"
        assert data["mode"] == "offline"

    def test_mode_get_and_switch(self) -> None:
        client = _make_client()
        get_resp = client.get("/api/mode")
        assert get_resp.status_code == 200
        assert get_resp.json()["mode"] == "offline"

        post_resp = client.post("/api/mode", json={"mode": "online", "provider": "groq"})
        assert post_resp.status_code == 200
        data = post_resp.json()
        assert data["mode"] == "online"
        assert data["provider"] == "groq"
        assert data["llm_configured"] is False

    def test_index_serves_html(self) -> None:
        client = _make_client()
        resp = client.get("/")
        assert resp.status_code == 200
        assert "PulseLens" in resp.text


class TestAnalysisEndpoints:
    def test_demo_endpoint_full_payload(self) -> None:
        client = _make_client()
        resp = client.get("/api/demo")
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "demo"
        assert data["kpis"]["total_reviews"] == 32
        assert len(data["reviews"]) == 32
        assert len(data["insights"]["priority_queue"]) >= 1
        assert set(data["charts"].keys()) == {
            "sentiment_split",
            "sentiment_trend",
            "issue_categories",
            "emotion_distribution",
            "rating_vs_sentiment",
            "confidence_histogram",
        }

    def test_single_analyze(self) -> None:
        client = _make_client()
        resp = client.post(
            "/api/analyze",
            json={
                "text": "Customer support ignored my ticket twice and refund is still missing!",
                "rating": 1,
                "product": "VoltFast 65W Charger",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["sentiment"] == "Negative"
        assert data["suggested_reply"]
        assert 0.0 <= data["confidence"] <= 1.0

    def test_upload_csv(self) -> None:
        client = _make_client()
        csv_bytes = (
            b"date,product,rating,review\n"
            b"2026-12-01,Speaker Mini,5,Amazing sound and fast shipping!\n"
            b"2026-12-02,Speaker Mini,1,Box arrived crushed and battery drains quickly.\n"
        )
        resp = client.post(
            "/api/upload",
            files={"file": ("sample.csv", csv_bytes, "text/csv")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "upload"
        assert data["kpis"]["total_reviews"] == 2
        assert data["detected_columns"]["text"] == "review"

    def test_upload_excel(self) -> None:
        client = _make_client()
        df = pd.DataFrame(
            [
                {
                    "review_date": "2026-12-10",
                    "item": "PulseWatch S3",
                    "stars": 5,
                    "comment": "Tracks workouts accurately and feels super reliable!",
                },
                {
                    "review_date": "2026-12-11",
                    "item": "PulseWatch S3",
                    "stars": 2,
                    "comment": "Checkout crashed twice on mobile Safari.",
                },
            ]
        )
        buf = io.BytesIO()
        df.to_excel(buf, index=False, engine="openpyxl")
        resp = client.post(
            "/api/upload",
            files={
                "file": (
                    "reviews.xlsx",
                    buf.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["kpis"]["total_reviews"] == 2
        assert data["detected_columns"]["text"] == "comment"

    def test_upload_large_batch_exceeds_5000_cap(self) -> None:
        """Ensure uploads >5,000 rows are fully aggregated without truncating at 5,000."""
        client = _make_client()
        header = b"date,product,rating,review\n"
        sample_rows = (
            b"2026-12-01,Speaker Mini,5,Amazing sound and fast shipping!\n"
            b"2026-12-02,Speaker Mini,1,Delivery delayed and box arrived crushed!\n"
            b"2026-12-03,Speaker Mini,3,Average speaker nothing special.\n"
        )
        csv_bytes = header + (sample_rows * 2000)  # 6,000 rows
        resp = client.post(
            "/api/upload",
            files={"file": ("large_6k.csv", csv_bytes, "text/csv")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["kpis"]["total_reviews"] == 6000
        assert data["total_rows_in_file"] == 6000
        assert data["preview_truncated"] is True
        assert len(data["reviews"]) == 1000
        assert sum(data["charts"]["sentiment_split"].values()) == 6000

    def test_upload_invalid_extension(self) -> None:
        client = _make_client()
        resp = client.post(
            "/api/upload",
            files={"file": ("notes.txt", b"hello world", "text/plain")},
        )
        assert resp.status_code == 400

    def test_export_csv_and_filter(self) -> None:
        client = _make_client()
        client.get("/api/demo")
        resp_all = client.get("/api/export")
        assert resp_all.status_code == 200
        assert "text/csv" in resp_all.headers["content-type"]
        assert "suggested_reply" in resp_all.text

        resp_neg = client.get("/api/export?sentiment=Negative")
        assert resp_neg.status_code == 200
        df = pd.read_csv(io.StringIO(resp_neg.text))
        assert not df.empty
        assert set(df["sentiment"].unique()) == {"Negative"}
