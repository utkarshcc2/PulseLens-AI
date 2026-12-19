"""Pydantic v2 schemas for PulseLens AI API contracts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SentimentLabel = Literal["Positive", "Neutral", "Negative"]
EmotionLabel = Literal[
    "Joy",
    "Trust",
    "Neutral",
    "Frustration",
    "Disappointment",
    "Anger",
]
IssueCategory = Literal[
    "Delivery & Shipping",
    "Product Quality",
    "Customer Support",
    "Pricing & Value",
    "Packaging",
    "App & Checkout",
    "Returns & Refunds",
    "General Praise",
]
PriorityLevel = Literal["High", "Medium", "Low"]
AnalyzerMode = Literal["offline", "online"]
LLMProvider = Literal["gemini", "groq", "openai", "ollama"]


class HealthResponse(BaseModel):
    """Response schema for GET /health."""

    status: Literal["ok"] = "ok"
    app: str = "PulseLens AI"
    version: str
    mode: AnalyzerMode
    provider: LLMProvider
    llm_configured: bool
    cached_reviews: int


class ModeResponse(BaseModel):
    """Response schema for GET/POST /api/mode."""

    mode: AnalyzerMode
    provider: LLMProvider
    model: str
    llm_configured: bool
    available_providers: dict[str, bool]
    note: str


class ModeUpdateRequest(BaseModel):
    """Request schema for POST /api/mode."""

    mode: AnalyzerMode
    provider: LLMProvider | None = None
    model: str | None = None


class AnalyzeRequest(BaseModel):
    """Request schema for POST /api/analyze."""

    text: str = Field(..., min_length=2, max_length=4000, description="Customer review text")
    rating: int | None = Field(default=None, ge=1, le=5, description="Optional star rating (1-5)")
    product: str | None = Field(default=None, max_length=120)
    use_llm: bool | None = Field(default=None, description="Override active mode for this request")


class AnalyzeResponse(BaseModel):
    """Response schema for single-review analysis."""

    text: str
    sentiment: SentimentLabel
    score: float = Field(..., ge=-1.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    emotion: EmotionLabel
    issue_category: IssueCategory
    keywords: list[str]
    suggested_reply: str
    engine: str
    rating: int | None = None
    product: str | None = None
    fallback_used: bool = False


class AnalyzedReview(BaseModel):
    """Single row in a batch-analyzed dataset."""

    id: int
    text: str
    rating: int | None = None
    date: str
    product: str
    sentiment: SentimentLabel
    score: float
    confidence: float
    emotion: EmotionLabel
    issue_category: IssueCategory
    keywords: list[str]
    suggested_reply: str
    engine: str


class KPIMetrics(BaseModel):
    """Top-level KPI summary cards."""

    total_reviews: int
    positive_rate: float
    neutral_rate: float
    negative_rate: float
    avg_confidence: float
    avg_rating: float | None = None
    top_issue: str
    top_issue_count: int


class PriorityItem(BaseModel):
    """Actionable item in the Priority Fix Queue."""

    category: str
    priority: PriorityLevel
    negative_count: int
    total_count: int
    share_pct: float
    avg_sentiment: float
    recommended_action: str
    sample_quote: str


class SentimentTrendSeries(BaseModel):
    """Time-series sentiment counts for trend line chart."""

    labels: list[str]
    positive: list[int]
    neutral: list[int]
    negative: list[int]


class IssueBreakdownSeries(BaseModel):
    """Stacked bar dataset by issue category."""

    labels: list[str]
    positive: list[int]
    neutral: list[int]
    negative: list[int]


class RatingSentimentSeries(BaseModel):
    """Grouped bar dataset comparing star rating vs sentiment."""

    labels: list[str]
    positive: list[int]
    neutral: list[int]
    negative: list[int]


class HistogramSeries(BaseModel):
    """Confidence score histogram bins."""

    labels: list[str]
    counts: list[int]


class ChartData(BaseModel):
    """All 6 Chart.js datasets bundled for the Analytics Studio."""

    sentiment_split: dict[str, int]
    sentiment_trend: SentimentTrendSeries
    issue_categories: IssueBreakdownSeries
    emotion_distribution: dict[str, int]
    rating_vs_sentiment: RatingSentimentSeries
    confidence_histogram: HistogramSeries


class InsightsPayload(BaseModel):
    """AI Executive Summary + Priority Fix Queue."""

    executive_summary: str
    highlights: list[str]
    priority_queue: list[PriorityItem]


class BatchDashboardResponse(BaseModel):
    """Full dashboard response returned by /api/demo and /api/upload."""

    source: str
    filename: str | None = None
    engine: str
    kpis: KPIMetrics
    insights: InsightsPayload
    charts: ChartData
    reviews: list[AnalyzedReview]
    detected_columns: dict[str, str | None] = Field(default_factory=dict)
    total_rows_in_file: int = 0
    preview_truncated: bool = False
