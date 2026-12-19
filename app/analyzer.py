"""Offline NLP sentiment/emotion/issue analyzer + optional online LLM client."""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

import httpx

from app.config import DEFAULT_MODELS, Settings
from app.schemas import (
    AnalyzeResponse,
    AnalyzerMode,
    EmotionLabel,
    IssueCategory,
    LLMProvider,
    SentimentLabel,
)

TOKEN_RE = re.compile(r"[a-zA-Z0-9']+")

POSITIVE_WORDS: dict[str, float] = {
    "amazing": 0.9,
    "awesome": 0.85,
    "best": 0.9,
    "bright": 0.35,
    "comfortable": 0.7,
    "compact": 0.3,
    "early": 0.45,
    "effortlessly": 0.65,
    "excellent": 0.9,
    "exceeded": 0.85,
    "fair": 0.35,
    "fantastic": 0.95,
    "fast": 0.6,
    "fine": 0.15,
    "friendly": 0.6,
    "good": 0.55,
    "great": 0.8,
    "happy": 0.8,
    "helpful": 0.65,
    "incredible": 0.9,
    "love": 0.9,
    "loved": 0.9,
    "neat": 0.5,
    "nice": 0.5,
    "perfect": 0.95,
    "pleased": 0.7,
    "punch": 0.4,
    "quick": 0.55,
    "quiet": 0.4,
    "quieter": 0.5,
    "recommend": 0.8,
    "reliable": 0.7,
    "satisfied": 0.7,
    "secure": 0.5,
    "sleek": 0.55,
    "smooth": 0.65,
    "solid": 0.6,
    "solved": 0.7,
    "spotless": 0.75,
    "super": 0.7,
    "thoughtful": 0.6,
    "vibrant": 0.55,
    "well": 0.45,
    "worth": 0.55,
    "accurate": 0.6,
    "accurately": 0.6,
    "hassle": -0.3,
    "improved": 0.65,
}

NEGATIVE_WORDS: dict[str, float] = {
    "awful": -0.9,
    "bad": -0.7,
    "broke": -0.8,
    "broken": -0.85,
    "bug": -0.65,
    "canned": -0.45,
    "cheap": -0.65,
    "complaints": -0.5,
    "crack": -0.65,
    "crashing": -0.8,
    "crashed": -0.8,
    "crushed": -0.8,
    "damaged": -0.85,
    "defective": -0.9,
    "delayed": -0.7,
    "disappointed": -0.8,
    "disappointing": -0.8,
    "drains": -0.65,
    "expensive": -0.55,
    "failed": -0.75,
    "frustrating": -0.8,
    "frustrated": -0.8,
    "hate": -0.95,
    "ignored": -0.85,
    "inconsistent": -0.55,
    "late": -0.65,
    "missing": -0.75,
    "overpriced": -0.65,
    "poor": -0.75,
    "problem": -0.55,
    "ruined": -0.9,
    "scratched": -0.8,
    "slow": -0.6,
    "soaked": -0.75,
    "stuck": -0.6,
    "terrible": -0.95,
    "tight": -0.35,
    "torn": -0.7,
    "twice": -0.25,
    "unacceptable": -0.95,
    "unhelpful": -0.75,
    "unresponsive": -0.85,
    "waiting": -0.45,
    "worst": -0.95,
    "wrong": -0.7,
    "zero": -0.45,
}

NEGATIONS: set[str] = {
    "no",
    "not",
    "never",
    "neither",
    "nor",
    "didn't",
    "don't",
    "doesn't",
    "isn't",
    "wasn't",
    "weren't",
    "can't",
    "cannot",
    "won't",
    "hardly",
    "barely",
    "without",
}

INTENSIFIERS: dict[str, float] = {
    "very": 1.3,
    "really": 1.25,
    "extremely": 1.45,
    "absolutely": 1.4,
    "super": 1.25,
    "completely": 1.35,
    "totally": 1.3,
    "definitely": 1.2,
    "especially": 1.2,
    "slightly": 0.6,
    "somewhat": 0.7,
    "bit": 0.65,
}

ISSUE_KEYWORDS: dict[IssueCategory, tuple[str, ...]] = {
    "Delivery & Shipping": (
        "delivery",
        "delivered",
        "shipping",
        "shipped",
        "courier",
        "arrived",
        "late",
        "delayed",
        "tracking",
        "apartment",
        "missing",
    ),
    "Packaging": (
        "box",
        "package",
        "packaging",
        "crushed",
        "soaked",
        "torn",
        "sleeve",
        "foam",
        "insert",
        "sealed",
        "crack",
    ),
    "Customer Support": (
        "support",
        "ticket",
        "tickets",
        "agent",
        "service",
        "chat",
        "email",
        "emails",
        "ignored",
        "unresponsive",
        "warranty",
        "invoice",
    ),
    "Returns & Refunds": (
        "return",
        "returned",
        "returning",
        "refund",
        "refunded",
        "replacement",
        "exchange",
        "policy",
    ),
    "App & Checkout": (
        "app",
        "checkout",
        "safari",
        "mobile",
        "coupon",
        "promo",
        "payment",
        "loading",
        "bug",
        "crashing",
        "notifications",
        "ux",
    ),
    "Pricing & Value": (
        "price",
        "priced",
        "overpriced",
        "expensive",
        "cost",
        "value",
        "money",
        "sale",
        "worth",
        "discount",
        "credit",
    ),
    "Product Quality": (
        "quality",
        "material",
        "zipper",
        "battery",
        "screen",
        "scratched",
        "defective",
        "charger",
        "sound",
        "motor",
        "cushion",
        "cushions",
        "switches",
        "build",
        "works",
        "broke",
    ),
}

EMOTION_KEYWORDS: dict[EmotionLabel, tuple[str, ...]] = {
    "Anger": (
        "terrible",
        "unacceptable",
        "worst",
        "hate",
        "ruined",
        "ignored",
        "furious",
        "scam",
        "unresponsive",
    ),
    "Frustration": (
        "frustrating",
        "frustrated",
        "delayed",
        "crashing",
        "stuck",
        "waiting",
        "bug",
        "late",
        "twice",
        "missing",
    ),
    "Disappointment": (
        "disappointed",
        "disappointing",
        "cheap",
        "overpriced",
        "expensive",
        "scratched",
        "broke",
        "drains",
        "crushed",
        "torn",
        "soaked",
    ),
    "Trust": (
        "recommend",
        "reliable",
        "solid",
        "smooth",
        "accurate",
        "accurately",
        "secure",
        "solved",
        "fair",
        "again",
        "warranty",
    ),
    "Joy": (
        "love",
        "amazing",
        "awesome",
        "fantastic",
        "best",
        "happy",
        "exceeded",
        "incredible",
        "perfect",
        "spotless",
        "effortlessly",
    ),
}

STOPWORDS: set[str] = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "was",
    "were",
    "are",
    "but",
    "not",
    "have",
    "has",
    "had",
    "from",
    "into",
    "very",
    "just",
    "also",
    "been",
    "they",
    "them",
    "their",
    "would",
    "could",
    "should",
    "about",
    "after",
    "before",
    "than",
    "then",
    "only",
    "more",
    "some",
    "even",
    "over",
    "still",
    "much",
    "your",
    "will",
    "what",
    "when",
    "where",
    "which",
    "there",
    "here",
    "fine",
    "okay",
}

REPLY_TEMPLATES: dict[tuple[SentimentLabel, IssueCategory], str] = {
    (
        "Negative",
        "Delivery & Shipping",
    ): "We're truly sorry for the delivery delay and lack of tracking clarity. Please share your order ID so our logistics team can investigate immediately and make this right with a priority resolution or shipping credit.",
    (
        "Negative",
        "Packaging",
    ): "Thank you for flagging the damaged packaging. That is not the unboxing standard we aim for—please send us a quick photo with your order ID so we can replace any affected items and alert our fulfillment hub.",
    (
        "Negative",
        "Customer Support",
    ): "We sincerely apologize for the slow and unhelpful support experience. Your case is being escalated to a senior specialist—please reply with your ticket number so we can resolve it today.",
    (
        "Negative",
        "Returns & Refunds",
    ): "We're sorry your return and refund have taken longer than promised. Please share your return reference so we can expedite the payout immediately and confirm once it clears.",
    (
        "Negative",
        "App & Checkout",
    ): "Thanks for reporting this checkout issue—we understand how frustrating that is. Our engineering team is reviewing this flow, and we'd love to honor any promo discount manually on your order.",
    (
        "Negative",
        "Pricing & Value",
    ): "We appreciate your honest feedback on pricing and value. We constantly benchmark our quality and cost, and we'll share your notes with our product team while keeping you posted on upcoming bundles and offers.",
    (
        "Negative",
        "Product Quality",
    ): "We're very sorry the product didn't meet our quality standard. Please reach out with your order number so we can arrange a free replacement or full refund under warranty right away.",
}


def _tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in TOKEN_RE.findall(text)]


def _extract_keywords(tokens: list[str], limit: int = 5) -> list[str]:
    filtered = [t for t in tokens if len(t) >= 4 and t not in STOPWORDS and not t.isdigit()]
    if not filtered:
        return []
    counts = Counter(filtered)
    return [word for word, _ in counts.most_common(limit)]


def _detect_issue(tokens: list[str], sentiment: SentimentLabel) -> IssueCategory:
    token_set = set(tokens)
    best_cat: IssueCategory | None = None
    best_hits = 0

    for category, kw_tuple in ISSUE_KEYWORDS.items():
        hits = sum(1 for kw in kw_tuple if kw in token_set)
        if hits > best_hits:
            best_hits = hits
            best_cat = category

    if best_cat is not None and best_hits > 0:
        return best_cat
    if sentiment == "Positive":
        return "General Praise"
    return "Product Quality"


def _detect_emotion(tokens: list[str], sentiment: SentimentLabel, abs_score: float) -> EmotionLabel:
    token_set = set(tokens)
    scores: dict[EmotionLabel, int] = {}
    for emotion, kw_tuple in EMOTION_KEYWORDS.items():
        hits = sum(1 for kw in kw_tuple if kw in token_set)
        if hits > 0:
            scores[emotion] = hits

    if sentiment == "Positive":
        pos_candidates: dict[EmotionLabel, int] = {
            k: v for k, v in scores.items() if k in ("Joy", "Trust")
        }
        if pos_candidates:
            return max(pos_candidates, key=lambda k: pos_candidates[k])
        return "Joy" if abs_score >= 0.55 else "Trust"

    if sentiment == "Negative":
        neg_candidates: dict[EmotionLabel, int] = {
            k: v for k, v in scores.items() if k in ("Anger", "Frustration", "Disappointment")
        }
        if neg_candidates:
            return max(neg_candidates, key=lambda k: neg_candidates[k])
        if abs_score >= 0.72:
            return "Anger"
        return "Frustration" if abs_score >= 0.4 else "Disappointment"

    return "Neutral"


def _build_reply(
    sentiment: SentimentLabel,
    issue: IssueCategory,
    product: str | None,
) -> str:
    product_ref = f" for your {product}" if product else ""
    if sentiment == "Negative":
        return REPLY_TEMPLATES.get(
            (sentiment, issue),
            f"We're sorry for the disappointing experience{product_ref}. Please share your order details so our team can resolve this quickly.",
        )
    if sentiment == "Positive":
        return (
            f"Thank you so much for the wonderful feedback{product_ref}! "
            "We're thrilled you had a great experience and can't wait to serve you again."
        )
    return (
        f"Thanks for sharing your balanced feedback{product_ref}. "
        "We're always looking to turn a good experience into a five-star one—let us know if there's anything we can improve."
    )


def analyze_offline_fast(
    text: str,
    rating: int | None = None,
) -> tuple[SentimentLabel, float, float, EmotionLabel, IssueCategory]:
    """Ultra-fast, zero-allocation sentiment scoring for large batch uploads (100k+ rows)."""
    tokens = TOKEN_RE.findall(text.lower())
    raw_score = 0.0
    matched_signals = 0
    negate_window = 0
    intensifier = 1.0
    clause_weight = 1.0

    pos_get = POSITIVE_WORDS.get
    neg_get = NEGATIVE_WORDS.get
    int_get = INTENSIFIERS.get

    for tok in tokens:
        if tok in ("but", "however", "though", "although", "except"):
            clause_weight = 1.25
            negate_window = 0
            intensifier = 1.0
            continue
        if tok in NEGATIONS:
            negate_window = 3
            continue
        mult = int_get(tok)
        if mult is not None:
            intensifier = mult
            continue
        word_val = pos_get(tok)
        if word_val is None:
            word_val = neg_get(tok, 0.0)
        if word_val != 0.0:
            if negate_window > 0:
                word_val *= -0.85
                negate_window = 0
            raw_score += word_val * intensifier * clause_weight
            matched_signals += 1
            intensifier = 1.0
        elif negate_window > 0:
            negate_window -= 1

    lower_text = text.lower()
    if "no complaints" in lower_text:
        raw_score += 0.25
        matched_signals += 1
    if "hassle-free" in lower_text or "hassle free" in lower_text:
        raw_score += 0.9
        matched_signals += 1
    if "not worth" in lower_text:
        raw_score -= 0.75
        matched_signals += 1
    if "still waiting" in lower_text:
        raw_score -= 0.55
        matched_signals += 1

    lexical_score = raw_score / (abs(raw_score) + 1.25) if raw_score != 0.0 else 0.0
    if rating is not None:
        blended = (0.62 * lexical_score) + (0.38 * ((rating - 3) / 2.0))
    else:
        blended = lexical_score

    score = max(-1.0, min(1.0, round(blended, 3)))
    if score >= 0.18:
        sentiment: SentimentLabel = "Positive"
    elif score <= -0.18:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"

    base_conf = 0.52 + min(0.32, matched_signals * 0.075) + (abs(score) * 0.14)
    if rating is not None:
        rating_sent: SentimentLabel = (
            "Positive" if rating >= 4 else "Negative" if rating <= 2 else "Neutral"
        )
        base_conf += 0.06 if rating_sent == sentiment else -0.09
    confidence = max(0.42, min(0.98, round(base_conf, 3)))

    issue = _detect_issue(tokens, sentiment)
    emotion = _detect_emotion(tokens, sentiment, abs(score))
    return sentiment, score, confidence, emotion, issue


def analyze_offline(
    text: str,
    rating: int | None = None,
    product: str | None = None,
) -> AnalyzeResponse:
    """Fast, deterministic, zero-API-key sentiment, emotion, and issue analyzer."""
    tokens = _tokenize(text)
    raw_score = 0.0
    matched_signals = 0
    negate_window = 0
    intensifier = 1.0
    clause_weight = 1.0

    for tok in tokens:
        if tok in ("but", "however", "though", "although", "except"):
            clause_weight = 1.25
            negate_window = 0
            intensifier = 1.0
            continue

        if tok in NEGATIONS:
            negate_window = 3
            continue

        if tok in INTENSIFIERS:
            intensifier = INTENSIFIERS[tok]
            continue

        word_val = POSITIVE_WORDS.get(tok, NEGATIVE_WORDS.get(tok, 0.0))
        if word_val != 0.0:
            if negate_window > 0:
                word_val *= -0.85
                negate_window = 0
            raw_score += word_val * intensifier * clause_weight
            matched_signals += 1
            intensifier = 1.0
        elif negate_window > 0:
            negate_window -= 1

    # Explicit phrase adjustments
    lower_text = text.lower()
    if "no complaints" in lower_text:
        raw_score += 0.25
        matched_signals += 1
    if "hassle-free" in lower_text or "hassle free" in lower_text:
        raw_score += 0.9
        matched_signals += 1
    if "not worth" in lower_text:
        raw_score -= 0.75
        matched_signals += 1
    if "still waiting" in lower_text:
        raw_score -= 0.55
        matched_signals += 1

    # Normalize lexical score to [-1, 1]
    lexical_score = raw_score / (abs(raw_score) + 1.25) if raw_score != 0.0 else 0.0

    # Blend with star rating when provided
    if rating is not None:
        rating_score = (rating - 3) / 2.0  # 1->-1, 3->0, 5->+1
        blended = (0.62 * lexical_score) + (0.38 * rating_score)
    else:
        blended = lexical_score

    score = max(-1.0, min(1.0, round(blended, 3)))

    if score >= 0.18:
        sentiment: SentimentLabel = "Positive"
    elif score <= -0.18:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"

    # Estimate confidence based on signal count, magnitude, and rating agreement
    base_conf = 0.52 + min(0.32, matched_signals * 0.075) + (abs(score) * 0.14)
    if rating is not None:
        rating_sent: SentimentLabel = (
            "Positive" if rating >= 4 else "Negative" if rating <= 2 else "Neutral"
        )
        base_conf += 0.06 if rating_sent == sentiment else -0.09
    confidence = max(0.42, min(0.98, round(base_conf, 3)))

    issue = _detect_issue(tokens, sentiment)
    emotion = _detect_emotion(tokens, sentiment, abs(score))
    keywords = _extract_keywords(tokens, limit=5)
    suggested_reply = _build_reply(sentiment, issue, product)

    return AnalyzeResponse(
        text=text.strip(),
        sentiment=sentiment,
        score=score,
        confidence=confidence,
        emotion=emotion,
        issue_category=issue,
        keywords=keywords,
        suggested_reply=suggested_reply,
        engine="offline-nlp-v1",
        rating=rating,
        product=product,
        fallback_used=False,
    )


def _extract_json_object(raw: str) -> dict[str, Any]:
    """Extract JSON dict from raw LLM response (handles markdown code fences)."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM response did not contain a JSON object.")
    parsed: Any = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM JSON payload must be an object.")
    return parsed


def _build_llm_prompt(text: str, rating: int | None, product: str | None) -> str:
    meta_parts: list[str] = []
    if rating is not None:
        meta_parts.append(f"Star Rating: {rating}/5")
    if product:
        meta_parts.append(f"Product: {product}")
    meta = " | ".join(meta_parts) if meta_parts else "No metadata"
    return (
        "Analyze the customer review and respond ONLY with valid JSON using keys:\n"
        '{"sentiment":"Positive|Neutral|Negative","score":-1.0..1.0,"confidence":0.0..1.0,'
        '"emotion":"Joy|Trust|Neutral|Frustration|Disappointment|Anger",'
        '"issue_category":"Delivery & Shipping|Product Quality|Customer Support|Pricing & Value|Packaging|App & Checkout|Returns & Refunds|General Praise",'
        '"keywords":["kw1","kw2"],"suggested_reply":"empathetic concise reply"}\n\n'
        f"Metadata: {meta}\nReview: {text}"
    )


async def _call_llm(
    settings: Settings,
    provider: LLMProvider,
    model: str,
    prompt: str,
) -> dict[str, Any]:
    timeout = httpx.Timeout(settings.request_timeout_sec)
    async with httpx.AsyncClient(timeout=timeout) as client:
        if provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
                f":generateContent?key={settings.gemini_api_key}"
            )
            gemini_payload: dict[str, Any] = {"contents": [{"parts": [{"text": prompt}]}]}
            resp = await client.post(url, json=gemini_payload)
            resp.raise_for_status()
            data = resp.json()
            text_out = str(data["candidates"][0]["content"]["parts"][0]["text"])
            return _extract_json_object(text_out)

        if provider in ("groq", "openai"):
            url = (
                "https://api.groq.com/openai/v1/chat/completions"
                if provider == "groq"
                else "https://api.openai.com/v1/chat/completions"
            )
            headers = {"Authorization": f"Bearer {settings.api_key_for(provider)}"}
            chat_payload: dict[str, Any] = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
            }
            resp = await client.post(url, headers=headers, json=chat_payload)
            resp.raise_for_status()
            data = resp.json()
            text_out = str(data["choices"][0]["message"]["content"])
            return _extract_json_object(text_out)

        # Ollama local endpoint
        url = f"{settings.ollama_base_url}/api/generate"
        ollama_payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
        resp = await client.post(url, json=ollama_payload)
        resp.raise_for_status()
        data = resp.json()
        return _extract_json_object(str(data["response"]))


def _coerce_llm_response(
    parsed: dict[str, Any],
    text: str,
    rating: int | None,
    product: str | None,
    engine: str,
) -> AnalyzeResponse:
    valid_sentiments = {"Positive", "Neutral", "Negative"}
    valid_emotions = {"Joy", "Trust", "Neutral", "Frustration", "Disappointment", "Anger"}
    valid_issues = {
        "Delivery & Shipping",
        "Product Quality",
        "Customer Support",
        "Pricing & Value",
        "Packaging",
        "App & Checkout",
        "Returns & Refunds",
        "General Praise",
    }

    baseline = analyze_offline(text, rating=rating, product=product)
    raw_sent = str(parsed.get("sentiment", baseline.sentiment)).title()
    sentiment: SentimentLabel = (
        raw_sent if raw_sent in valid_sentiments else baseline.sentiment  # type: ignore[assignment]
    )
    raw_emo = str(parsed.get("emotion", baseline.emotion)).title()
    emotion: EmotionLabel = (
        raw_emo if raw_emo in valid_emotions else baseline.emotion  # type: ignore[assignment]
    )
    raw_issue = str(parsed.get("issue_category", baseline.issue_category))
    issue_category: IssueCategory = (
        raw_issue if raw_issue in valid_issues else baseline.issue_category  # type: ignore[assignment]
    )

    try:
        score = max(-1.0, min(1.0, round(float(parsed.get("score", baseline.score)), 3)))
    except (TypeError, ValueError):
        score = baseline.score

    try:
        confidence = max(
            0.0, min(1.0, round(float(parsed.get("confidence", baseline.confidence)), 3))
        )
    except (TypeError, ValueError):
        confidence = baseline.confidence

    raw_kws = parsed.get("keywords", baseline.keywords)
    keywords = [str(k) for k in raw_kws[:6]] if isinstance(raw_kws, list) else baseline.keywords
    suggested_reply = str(parsed.get("suggested_reply") or baseline.suggested_reply).strip()

    return AnalyzeResponse(
        text=text.strip(),
        sentiment=sentiment,
        score=score,
        confidence=confidence,
        emotion=emotion,
        issue_category=issue_category,
        keywords=keywords,
        suggested_reply=suggested_reply,
        engine=engine,
        rating=rating,
        product=product,
        fallback_used=False,
    )


class SentimentEngine:
    """Stateful wrapper coordinating offline NLP and optional online LLM mode."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.mode: AnalyzerMode = settings.default_mode
        self.provider: LLMProvider = settings.default_provider
        self.model: str = DEFAULT_MODELS[self.provider]

    def set_mode(
        self,
        mode: AnalyzerMode,
        provider: LLMProvider | None = None,
        model: str | None = None,
    ) -> None:
        self.mode = mode
        if provider is not None:
            self.provider = provider
            self.model = model or DEFAULT_MODELS[provider]
        elif model is not None:
            self.model = model

    @property
    def active_engine_label(self) -> str:
        if self.mode == "online" and self.settings.provider_configured(self.provider):
            return f"{self.provider}:{self.model}"
        return "offline-nlp-v1"

    def available_providers(self) -> dict[str, bool]:
        providers: tuple[LLMProvider, ...] = ("gemini", "groq", "openai", "ollama")
        return {p: self.settings.provider_configured(p) for p in providers}

    async def analyze(
        self,
        text: str,
        rating: int | None = None,
        product: str | None = None,
        use_llm: bool | None = None,
    ) -> AnalyzeResponse:
        want_llm = self.mode == "online" if use_llm is None else use_llm
        if want_llm and self.settings.provider_configured(self.provider):
            prompt = _build_llm_prompt(text, rating, product)
            try:
                parsed = await _call_llm(self.settings, self.provider, self.model, prompt)
                return _coerce_llm_response(
                    parsed,
                    text=text,
                    rating=rating,
                    product=product,
                    engine=f"{self.provider}:{self.model}",
                )
            except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError):
                fallback = analyze_offline(text, rating=rating, product=product)
                fallback.fallback_used = True
                fallback.engine = f"offline-nlp-v1 (fallback from {self.provider})"
                return fallback

        result = analyze_offline(text, rating=rating, product=product)
        if want_llm:
            result.fallback_used = True
            result.engine = f"offline-nlp-v1 ({self.provider} not configured)"
        return result
