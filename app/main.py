"""FastAPI entry point for PulseLens AI."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.analyzer import SentimentEngine, analyze_offline, analyze_offline_fast
from app.config import Settings
from app.data_io import export_reviews_csv, parse_upload_columns
from app.demo_data import DEMO_REVIEWS
from app.insights import StreamingBatchAggregator, build_charts, build_insights, compute_kpis
from app.schemas import (
    AnalyzedReview,
    AnalyzeRequest,
    AnalyzeResponse,
    BatchDashboardResponse,
    HealthResponse,
    ModeResponse,
    ModeUpdateRequest,
    SentimentLabel,
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class AppState:
    """In-memory state holding active engine and latest analyzed dataset."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = SentimentEngine(settings)
        self.cached_reviews: list[AnalyzedReview] = []


def create_app(settings: Settings | None = None) -> FastAPI:
    """Factory creating a configured FastAPI app instance."""
    cfg = settings or Settings.from_env()
    state = AppState(cfg)

    application = FastAPI(
        title="PulseLens AI",
        description="GenAI-Powered Sentiment Analysis & Customer Insights API",
        version=__version__,
    )
    application.state.pulselens = state

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    async def _run_batch(
        rows: Sequence[dict[str, Any]],
        source: str,
        filename: str | None = None,
        detected_columns: dict[str, str | None] | None = None,
    ) -> BatchDashboardResponse:
        analyzed: list[AnalyzedReview] = []
        for idx, row in enumerate(rows, start=1):
            text = str(row["text"])
            rating = row.get("rating")
            rating_int = int(rating) if isinstance(rating, int) else None
            product = str(row.get("product") or "General Product")
            date_str = str(row.get("date") or "")

            result = await state.engine.analyze(
                text=text,
                rating=rating_int,
                product=product,
            )
            analyzed.append(
                AnalyzedReview(
                    id=idx,
                    text=result.text,
                    rating=rating_int,
                    date=date_str,
                    product=product,
                    sentiment=result.sentiment,
                    score=result.score,
                    confidence=result.confidence,
                    emotion=result.emotion,
                    issue_category=result.issue_category,
                    keywords=result.keywords,
                    suggested_reply=result.suggested_reply,
                    engine=result.engine,
                )
            )

        state.cached_reviews = analyzed
        kpis = compute_kpis(analyzed)
        insights = build_insights(analyzed, kpis)
        charts = build_charts(analyzed)

        return BatchDashboardResponse(
            source=source,
            filename=filename,
            engine=state.engine.active_engine_label,
            kpis=kpis,
            insights=insights,
            charts=charts,
            reviews=analyzed,
            detected_columns=detected_columns or {},
            total_rows_in_file=len(analyzed),
            preview_truncated=False,
        )

    @application.get("/health", response_model=HealthResponse, tags=["System"])
    async def health() -> HealthResponse:
        return HealthResponse(
            version=__version__,
            mode=state.engine.mode,
            provider=state.engine.provider,
            llm_configured=state.settings.provider_configured(state.engine.provider),
            cached_reviews=len(state.cached_reviews),
        )

    @application.get("/api/mode", response_model=ModeResponse, tags=["Config"])
    async def get_mode() -> ModeResponse:
        configured = state.settings.provider_configured(state.engine.provider)
        note = (
            f"Online LLM active via {state.engine.provider} ({state.engine.model})."
            if state.engine.mode == "online" and configured
            else f"Offline NLP engine active (zero API key required). "
            f"Selected LLM provider '{state.engine.provider}' "
            f"{'is configured' if configured else 'needs credentials in environment variables'}."
        )
        return ModeResponse(
            mode=state.engine.mode,
            provider=state.engine.provider,
            model=state.engine.model,
            llm_configured=configured,
            available_providers=state.engine.available_providers(),
            note=note,
        )

    @application.post("/api/mode", response_model=ModeResponse, tags=["Config"])
    async def update_mode(body: ModeUpdateRequest) -> ModeResponse:
        state.engine.set_mode(mode=body.mode, provider=body.provider, model=body.model)
        configured = state.settings.provider_configured(state.engine.provider)
        if body.mode == "online" and not configured:
            note = (
                f"Switched preference to online ({state.engine.provider}), "
                "but no API key is configured—requests will gracefully fall back to offline NLP."
            )
        elif body.mode == "online":
            note = f"Online LLM enabled using {state.engine.provider} ({state.engine.model})."
        else:
            note = "Offline NLP engine active (fast, deterministic, zero API key required)."
        return ModeResponse(
            mode=state.engine.mode,
            provider=state.engine.provider,
            model=state.engine.model,
            llm_configured=configured,
            available_providers=state.engine.available_providers(),
            note=note,
        )

    @application.get("/api/demo", response_model=BatchDashboardResponse, tags=["Analysis"])
    async def load_demo() -> BatchDashboardResponse:
        rows: list[dict[str, Any]] = [dict(r) for r in DEMO_REVIEWS]
        return await _run_batch(
            rows=rows,
            source="demo",
            filename="sample_ecommerce_reviews.csv",
            detected_columns={
                "text": "text",
                "rating": "rating",
                "date": "date",
                "product": "product",
            },
        )

    @application.post("/api/upload", response_model=BatchDashboardResponse, tags=["Analysis"])
    async def upload_file(file: Annotated[UploadFile, File(...)]) -> BatchDashboardResponse:
        filename = file.filename or "upload.csv"
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(content) > state.settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds {state.settings.max_upload_bytes // (1024 * 1024)} MB limit.",
            )
        try:
            texts, ratings, dates, products, detected, total_rows_in_file = parse_upload_columns(
                filename=filename,
                content=content,
                max_rows=state.settings.max_upload_rows,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Could not parse file '{filename}': {exc}",
            ) from exc

        total = len(texts)
        preview_limit = state.settings.max_preview_rows

        # Small batches may use configured LLM mode; large batches always use ultra-fast offline NLP
        if total <= state.settings.max_llm_batch_rows:
            rows_small: list[dict[str, Any]] = [
                {"text": t, "rating": r, "date": d, "product": p}
                for t, r, d, p in zip(texts, ratings, dates, products, strict=True)
            ]
            return await _run_batch(
                rows=rows_small,
                source="upload",
                filename=filename,
                detected_columns=detected,
            )

        agg = StreamingBatchAggregator()
        preview_reviews: list[AnalyzedReview] = []
        for idx, (text, rating, date_str, product) in enumerate(
            zip(texts, ratings, dates, products, strict=True), start=1
        ):
            sentiment, score, confidence, emotion, issue = analyze_offline_fast(text, rating=rating)
            agg.add(
                text=text,
                rating=rating,
                date_str=date_str,
                sentiment=sentiment,
                score=score,
                confidence=confidence,
                emotion=emotion,
                issue_category=issue,
            )
            if idx <= preview_limit:
                full = analyze_offline(text, rating=rating, product=product)
                preview_reviews.append(
                    AnalyzedReview(
                        id=idx,
                        text=full.text,
                        rating=rating,
                        date=date_str,
                        product=product,
                        sentiment=full.sentiment,
                        score=full.score,
                        confidence=full.confidence,
                        emotion=full.emotion,
                        issue_category=full.issue_category,
                        keywords=full.keywords,
                        suggested_reply=full.suggested_reply,
                        engine="offline-nlp-v1",
                    )
                )

        state.cached_reviews = preview_reviews
        kpis, insights, charts = agg.finalize()
        return BatchDashboardResponse(
            source="upload",
            filename=filename,
            engine="offline-nlp-v1 (batch fast mode)",
            kpis=kpis,
            insights=insights,
            charts=charts,
            reviews=preview_reviews,
            detected_columns=detected,
            total_rows_in_file=total_rows_in_file,
            preview_truncated=total > preview_limit,
        )

    @application.post("/api/analyze", response_model=AnalyzeResponse, tags=["Analysis"])
    async def analyze_single(body: AnalyzeRequest) -> AnalyzeResponse:
        return await state.engine.analyze(
            text=body.text,
            rating=body.rating,
            product=body.product,
            use_llm=body.use_llm,
        )

    @application.get("/api/export", tags=["Export"])
    async def export_csv(
        sentiment: Annotated[SentimentLabel | None, Query()] = None,
    ) -> Response:
        if not state.cached_reviews:
            # Automatically populate with demo dataset if nothing has been loaded yet
            await load_demo()
        reviews = state.cached_reviews
        if sentiment is not None:
            reviews = [r for r in reviews if r.sentiment == sentiment]
        csv_bytes = export_reviews_csv(reviews)
        suffix = f"_{sentiment.lower()}" if sentiment else ""
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="pulselens_reviews{suffix}.csv"'
            },
        )

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    async def serve_index() -> FileResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="Frontend assets not found.")
        return FileResponse(str(index_path))

    return application


app = create_app()
