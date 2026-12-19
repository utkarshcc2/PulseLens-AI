"""Unit tests for the offline NLP analyzer and LLM fallback logic."""

from __future__ import annotations

import pytest

from app.analyzer import SentimentEngine, analyze_offline
from app.config import Settings


class TestOfflineAnalyzer:
    def test_positive_review(self) -> None:
        result = analyze_offline(
            "Absolutely love this product! Incredible sound clarity and fast delivery.",
            rating=5,
            product="Aura ANC Headphones",
        )
        assert result.sentiment == "Positive"
        assert result.score > 0.3
        assert 0.5 <= result.confidence <= 0.98
        assert result.emotion in ("Joy", "Trust")
        assert result.engine == "offline-nlp-v1"
        assert "Aura ANC Headphones" in result.suggested_reply

    def test_negative_delivery_review(self) -> None:
        result = analyze_offline(
            "Delivery was delayed by 6 days with zero tracking updates. Very frustrating!",
            rating=1,
            product="BlendPro 900",
        )
        assert result.sentiment == "Negative"
        assert result.score < -0.3
        assert result.issue_category == "Delivery & Shipping"
        assert result.emotion in ("Frustration", "Anger", "Disappointment")
        assert len(result.keywords) > 0

    def test_negation_flips_polarity(self) -> None:
        result = analyze_offline("Not good at all, really not worth the money.")
        assert result.sentiment == "Negative"
        assert result.score < 0.0

    def test_neutral_review(self) -> None:
        result = analyze_offline("Average desk lamp. Arrived on time and matches the listing.")
        assert result.sentiment == "Neutral"
        assert -0.25 <= result.score <= 0.25

    def test_packaging_issue_detection(self) -> None:
        result = analyze_offline(
            "Box arrived crushed and soaked from the rain, outer sleeve torn.",
            rating=2,
        )
        assert result.sentiment == "Negative"
        assert result.issue_category == "Packaging"


class TestSentimentEngineFallback:
    @pytest.mark.asyncio
    async def test_online_without_key_falls_back_gracefully(self) -> None:
        settings = Settings(default_mode="online", default_provider="gemini", gemini_api_key="")
        engine = SentimentEngine(settings)
        res = await engine.analyze("Great value and super fast shipping!", rating=5)
        assert res.sentiment == "Positive"
        assert res.fallback_used is True
        assert "not configured" in res.engine
