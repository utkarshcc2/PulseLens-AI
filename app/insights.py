"""KPI aggregation, executive summary, priority fix queue, and chart builders."""

from __future__ import annotations

from collections import Counter, defaultdict

from app.schemas import (
    AnalyzedReview,
    ChartData,
    HistogramSeries,
    InsightsPayload,
    IssueBreakdownSeries,
    KPIMetrics,
    PriorityItem,
    PriorityLevel,
    RatingSentimentSeries,
    SentimentTrendSeries,
)

RECOMMENDED_ACTIONS: dict[str, str] = {
    "Delivery & Shipping": "Audit carrier SLAs, add proactive SMS/email delay alerts, and enforce photo proof of drop-off.",
    "Packaging": "Upgrade outer carton crush strength and add foam inserts on fragile SKUs before dispatch.",
    "Customer Support": "Enable auto-escalation for tickets older than 12h and replace canned replies with order-aware macros.",
    "Returns & Refunds": "Trigger instant store-credit or early refund release upon first return carrier scan.",
    "App & Checkout": "Reproduce mobile Safari promo-code bug, add idempotency keys to prevent double coupon charges.",
    "Pricing & Value": "Clarify value comparisons on product pages and introduce targeted loyalty bundles.",
    "Product Quality": "Increase batch QC sampling on flagged SKUs and tighten battery/wear inspection criteria.",
    "General Praise": "Feature top-rated reviews on PDPs and invite delighted buyers to a referral program.",
}


def compute_kpis(reviews: list[AnalyzedReview]) -> KPIMetrics:
    """Compute top-level KPI metrics from analyzed reviews."""
    total = len(reviews)
    if total == 0:
        return KPIMetrics(
            total_reviews=0,
            positive_rate=0.0,
            neutral_rate=0.0,
            negative_rate=0.0,
            avg_confidence=0.0,
            avg_rating=None,
            top_issue="None",
            top_issue_count=0,
        )

    sent_counts = Counter(r.sentiment for r in reviews)
    avg_conf = round(sum(r.confidence for r in reviews) / total * 100, 1)

    ratings = [r.rating for r in reviews if r.rating is not None]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None

    neg_issues = Counter(
        r.issue_category
        for r in reviews
        if r.sentiment == "Negative" and r.issue_category != "General Praise"
    )
    if neg_issues:
        top_issue_label, top_count = neg_issues.most_common(1)[0]
        top_issue = str(top_issue_label)
    else:
        top_issue = "None"
        top_count = 0

    return KPIMetrics(
        total_reviews=total,
        positive_rate=round(sent_counts["Positive"] / total * 100, 1),
        neutral_rate=round(sent_counts["Neutral"] / total * 100, 1),
        negative_rate=round(sent_counts["Negative"] / total * 100, 1),
        avg_confidence=avg_conf,
        avg_rating=avg_rating,
        top_issue=top_issue,
        top_issue_count=top_count,
    )


def build_priority_queue(reviews: list[AnalyzedReview]) -> list[PriorityItem]:
    """Rank issue categories by negative impact and assign High/Medium/Low badges."""
    grouped: dict[str, list[AnalyzedReview]] = defaultdict(list)
    for r in reviews:
        if r.issue_category == "General Praise":
            continue
        grouped[r.issue_category].append(r)

    total_neg = sum(1 for r in reviews if r.sentiment == "Negative")
    items: list[PriorityItem] = []

    for cat, rows in grouped.items():
        neg_rows = [r for r in rows if r.sentiment == "Negative"]
        if not neg_rows:
            continue
        neg_count = len(neg_rows)
        avg_sent = round(sum(r.score for r in rows) / len(rows), 2)
        share_pct = round((neg_count / total_neg * 100) if total_neg else 0.0, 1)

        if neg_count >= 3 or share_pct >= 20.0:
            priority: PriorityLevel = "High"
        elif neg_count >= 2 or share_pct >= 12.0:
            priority = "Medium"
        else:
            priority = "Low"

        worst = min(neg_rows, key=lambda r: r.score)
        quote = worst.text if len(worst.text) <= 130 else f"{worst.text[:127].rstrip()}..."

        items.append(
            PriorityItem(
                category=cat,
                priority=priority,
                negative_count=neg_count,
                total_count=len(rows),
                share_pct=share_pct,
                avg_sentiment=avg_sent,
                recommended_action=RECOMMENDED_ACTIONS.get(
                    cat, "Investigate recurring feedback and assign an owner."
                ),
                sample_quote=quote,
            )
        )

    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    items.sort(
        key=lambda item: (priority_rank[item.priority], -item.negative_count, item.avg_sentiment)
    )
    return items[:6]


def build_insights(reviews: list[AnalyzedReview], kpis: KPIMetrics) -> InsightsPayload:
    """Build AI Executive Summary narrative + actionable highlights."""
    queue = build_priority_queue(reviews)
    if not reviews:
        return InsightsPayload(
            executive_summary="No reviews loaded yet. Try Sample Data or upload a CSV/Excel file to generate insights.",
            highlights=[],
            priority_queue=[],
        )

    emotion_counts = Counter(r.emotion for r in reviews)
    top_emotion, top_emotion_count = emotion_counts.most_common(1)[0]
    rating_clause = (
        f" Average star rating stands at {kpis.avg_rating}/5."
        if kpis.avg_rating is not None
        else ""
    )

    if kpis.positive_rate >= 55:
        tone = "overall healthy customer sentiment"
    elif kpis.negative_rate >= 40:
        tone = "elevated customer friction requiring immediate attention"
    else:
        tone = "mixed customer sentiment with clear optimization headroom"

    if kpis.top_issue_count > 0:
        issue_sentence = (
            f"The leading driver of dissatisfaction is {kpis.top_issue} "
            f"({kpis.top_issue_count} negative mentions), "
        )
        risk_highlight = (
            f"Top Risk Driver: {kpis.top_issue} accounts for "
            f"{kpis.top_issue_count} negative review(s)."
        )
    else:
        issue_sentence = "No recurring negative issue drivers were detected in this dataset, "
        risk_highlight = (
            "Top Risk Driver: No negative issue clusters found "
            "(check if the uploaded text column contains full review sentences)."
        )

    summary = (
        f"Analyzed {kpis.total_reviews} customer reviews showing {tone}: "
        f"{kpis.positive_rate}% Positive, {kpis.neutral_rate}% Neutral, and {kpis.negative_rate}% Negative "
        f"(avg model confidence {kpis.avg_confidence}%).{rating_clause} "
        f"{issue_sentence}"
        f"while {top_emotion} is the single most frequent emotional signal ({top_emotion_count} reviews)."
    )

    highlights: list[str] = [
        risk_highlight,
        f"Dominant Emotion: {top_emotion} appears in {round(top_emotion_count / kpis.total_reviews * 100, 1)}% of reviews.",
    ]
    if queue:
        high_count = sum(1 for q in queue if q.priority == "High")
        highlights.append(
            f"Priority Queue: {high_count} High-severity theme(s) identified across {len(queue)} active issue areas."
        )

    return InsightsPayload(
        executive_summary=summary,
        highlights=highlights,
        priority_queue=queue,
    )


def build_charts(reviews: list[AnalyzedReview]) -> ChartData:
    """Construct datasets for all 6 Chart.js visualizations."""
    sent_split_counter = Counter(r.sentiment for r in reviews)
    sentiment_split = {
        "Positive": sent_split_counter["Positive"],
        "Neutral": sent_split_counter["Neutral"],
        "Negative": sent_split_counter["Negative"],
    }

    # Trend by date (group into sorted YYYY-MM-DD labels; bucket if > 14 dates)
    by_date: dict[str, Counter[str]] = defaultdict(Counter)
    for r in reviews:
        label = r.date[:10] if r.date else "Unknown"
        by_date[label][r.sentiment] += 1

    sorted_dates = sorted(by_date.keys())
    if len(sorted_dates) > 14:
        # Roll up by month YYYY-MM for cleaner line chart
        by_month: dict[str, Counter[str]] = defaultdict(Counter)
        for r in reviews:
            month_label = r.date[:7] if r.date and len(r.date) >= 7 else "Unknown"
            by_month[month_label][r.sentiment] += 1
        trend_labels = sorted(by_month.keys())
        trend_pos = [by_month[m]["Positive"] for m in trend_labels]
        trend_neu = [by_month[m]["Neutral"] for m in trend_labels]
        trend_neg = [by_month[m]["Negative"] for m in trend_labels]
    else:
        trend_labels = sorted_dates
        trend_pos = [by_date[d]["Positive"] for d in trend_labels]
        trend_neu = [by_date[d]["Neutral"] for d in trend_labels]
        trend_neg = [by_date[d]["Negative"] for d in trend_labels]

    # Issue Categories stacked bar
    by_issue: dict[str, Counter[str]] = defaultdict(Counter)
    for r in reviews:
        by_issue[r.issue_category][r.sentiment] += 1
    issue_labels = sorted(
        by_issue.keys(),
        key=lambda cat: sum(by_issue[cat].values()),
        reverse=True,
    )
    issue_pos = [by_issue[c]["Positive"] for c in issue_labels]
    issue_neu = [by_issue[c]["Neutral"] for c in issue_labels]
    issue_neg = [by_issue[c]["Negative"] for c in issue_labels]

    # Emotion Distribution bar
    emo_order = ["Joy", "Trust", "Neutral", "Disappointment", "Frustration", "Anger"]
    emo_counter: Counter[str] = Counter(r.emotion for r in reviews)
    emotion_distribution = {e: emo_counter[e] for e in emo_order}

    # Rating vs Sentiment grouped bar
    by_rating: dict[str, Counter[str]] = defaultdict(Counter)
    for r in reviews:
        key = f"{r.rating}★" if r.rating is not None else "Unrated"
        by_rating[key][r.sentiment] += 1
    rating_labels = [lbl for lbl in ("1★", "2★", "3★", "4★", "5★", "Unrated") if lbl in by_rating]
    if not rating_labels:
        rating_labels = ["1★", "2★", "3★", "4★", "5★"]
    rating_pos = [by_rating[k]["Positive"] for k in rating_labels]
    rating_neu = [by_rating[k]["Neutral"] for k in rating_labels]
    rating_neg = [by_rating[k]["Negative"] for k in rating_labels]

    # Confidence Histogram (5 buckets from 40% to 100%)
    bin_labels = ["40-55%", "55-70%", "70-80%", "80-90%", "90-100%"]
    bin_counts = [0, 0, 0, 0, 0]
    for r in reviews:
        pct = r.confidence * 100
        if pct < 55:
            bin_counts[0] += 1
        elif pct < 70:
            bin_counts[1] += 1
        elif pct < 80:
            bin_counts[2] += 1
        elif pct < 90:
            bin_counts[3] += 1
        else:
            bin_counts[4] += 1

    return ChartData(
        sentiment_split=sentiment_split,
        sentiment_trend=SentimentTrendSeries(
            labels=trend_labels,
            positive=trend_pos,
            neutral=trend_neu,
            negative=trend_neg,
        ),
        issue_categories=IssueBreakdownSeries(
            labels=issue_labels,
            positive=issue_pos,
            neutral=issue_neu,
            negative=issue_neg,
        ),
        emotion_distribution=emotion_distribution,
        rating_vs_sentiment=RatingSentimentSeries(
            labels=rating_labels,
            positive=rating_pos,
            neutral=rating_neu,
            negative=rating_neg,
        ),
        confidence_histogram=HistogramSeries(
            labels=bin_labels,
            counts=bin_counts,
        ),
    )


class StreamingBatchAggregator:
    """Memory-efficient aggregator computing KPIs, insights, and charts for 100k-1M+ rows."""

    def __init__(self) -> None:
        self.total: int = 0
        self.sent_counts: Counter[str] = Counter()
        self.conf_sum: float = 0.0
        self.rating_sum: int = 0
        self.rating_count: int = 0
        self.neg_issues: Counter[str] = Counter()
        self.emotion_counts: Counter[str] = Counter()
        self.by_issue: dict[str, Counter[str]] = defaultdict(Counter)
        self.by_date: dict[str, Counter[str]] = defaultdict(Counter)
        self.by_rating: dict[str, Counter[str]] = defaultdict(Counter)
        self.issue_score_sum: dict[str, float] = defaultdict(float)
        self.issue_total: Counter[str] = Counter()
        self.issue_worst_score: dict[str, float] = {}
        self.issue_worst_quote: dict[str, str] = {}
        self.hist_bins: list[int] = [0, 0, 0, 0, 0]

    def add(
        self,
        text: str,
        rating: int | None,
        date_str: str,
        sentiment: str,
        score: float,
        confidence: float,
        emotion: str,
        issue_category: str,
    ) -> None:
        self.total += 1
        self.sent_counts[sentiment] += 1
        self.conf_sum += confidence
        if rating is not None:
            self.rating_sum += rating
            self.rating_count += 1
            r_key = f"{rating}★"
        else:
            r_key = "Unrated"

        self.emotion_counts[emotion] += 1
        self.by_issue[issue_category][sentiment] += 1
        self.by_rating[r_key][sentiment] += 1
        d_key = date_str[:10] if date_str else "Unknown"
        self.by_date[d_key][sentiment] += 1

        if issue_category != "General Praise":
            self.issue_total[issue_category] += 1
            self.issue_score_sum[issue_category] += score
            if sentiment == "Negative":
                self.neg_issues[issue_category] += 1
                prev = self.issue_worst_score.get(issue_category)
                if prev is None or score < prev:
                    self.issue_worst_score[issue_category] = score
                    self.issue_worst_quote[issue_category] = (
                        text if len(text) <= 130 else f"{text[:127].rstrip()}..."
                    )

        pct = confidence * 100
        if pct < 55:
            self.hist_bins[0] += 1
        elif pct < 70:
            self.hist_bins[1] += 1
        elif pct < 80:
            self.hist_bins[2] += 1
        elif pct < 90:
            self.hist_bins[3] += 1
        else:
            self.hist_bins[4] += 1

    def finalize(self) -> tuple[KPIMetrics, InsightsPayload, ChartData]:
        total = self.total
        if total == 0:
            empty_kpis = compute_kpis([])
            return empty_kpis, build_insights([], empty_kpis), build_charts([])

        if self.neg_issues:
            top_lbl, top_cnt = self.neg_issues.most_common(1)[0]
            top_issue = str(top_lbl)
        else:
            top_issue, top_cnt = "None", 0

        kpis = KPIMetrics(
            total_reviews=total,
            positive_rate=round(self.sent_counts["Positive"] / total * 100, 1),
            neutral_rate=round(self.sent_counts["Neutral"] / total * 100, 1),
            negative_rate=round(self.sent_counts["Negative"] / total * 100, 1),
            avg_confidence=round(self.conf_sum / total * 100, 1),
            avg_rating=round(self.rating_sum / self.rating_count, 2) if self.rating_count else None,
            top_issue=top_issue,
            top_issue_count=top_cnt,
        )

        # Build priority queue
        total_neg = self.sent_counts["Negative"]
        queue: list[PriorityItem] = []
        for cat, neg_count in self.neg_issues.items():
            tot_cat = self.issue_total[cat]
            avg_sent = round(self.issue_score_sum[cat] / tot_cat, 2) if tot_cat else 0.0
            share_pct = round((neg_count / total_neg * 100) if total_neg else 0.0, 1)
            if neg_count >= 3 and share_pct >= 20.0:
                priority: PriorityLevel = "High"
            elif neg_count >= 2 or share_pct >= 12.0:
                priority = "Medium"
            else:
                priority = "Low"
            queue.append(
                PriorityItem(
                    category=cat,
                    priority=priority,
                    negative_count=neg_count,
                    total_count=tot_cat,
                    share_pct=share_pct,
                    avg_sentiment=avg_sent,
                    recommended_action=RECOMMENDED_ACTIONS.get(
                        cat, "Investigate recurring feedback and assign an owner."
                    ),
                    sample_quote=self.issue_worst_quote.get(cat, ""),
                )
            )
        priority_rank = {"High": 0, "Medium": 1, "Low": 2}
        queue.sort(
            key=lambda item: (
                priority_rank[item.priority],
                -item.negative_count,
                item.avg_sentiment,
            )
        )
        queue = queue[:6]

        top_emotion, top_emotion_count = self.emotion_counts.most_common(1)[0]
        rating_clause = (
            f" Average star rating stands at {kpis.avg_rating}/5."
            if kpis.avg_rating is not None
            else ""
        )
        if kpis.positive_rate >= 55:
            tone = "overall healthy customer sentiment"
        elif kpis.negative_rate >= 40:
            tone = "elevated customer friction requiring immediate attention"
        else:
            tone = "mixed customer sentiment with clear optimization headroom"

        if kpis.top_issue_count > 0:
            issue_sentence = (
                f"The leading driver of dissatisfaction is {kpis.top_issue} "
                f"({kpis.top_issue_count:,} negative mentions), "
            )
            risk_hl = (
                f"Top Risk Driver: {kpis.top_issue} accounts for "
                f"{kpis.top_issue_count:,} negative review(s)."
            )
        else:
            issue_sentence = "No recurring negative issue drivers were detected in this dataset, "
            risk_hl = (
                "Top Risk Driver: No negative issue clusters found "
                "(check if the uploaded text column contains full review sentences)."
            )

        summary = (
            f"Analyzed {total:,} customer reviews showing {tone}: "
            f"{kpis.positive_rate}% Positive, {kpis.neutral_rate}% Neutral, and {kpis.negative_rate}% Negative "
            f"(avg model confidence {kpis.avg_confidence}%).{rating_clause} "
            f"{issue_sentence}"
            f"while {top_emotion} is the single most frequent emotional signal ({top_emotion_count:,} reviews)."
        )
        highlights = [
            risk_hl,
            f"Dominant Emotion: {top_emotion} appears in {round(top_emotion_count / total * 100, 1)}% of reviews.",
        ]
        if queue:
            high_count = sum(1 for q in queue if q.priority == "High")
            highlights.append(
                f"Priority Queue: {high_count} High-severity theme(s) identified across {len(queue)} active issue areas."
            )
        insights = InsightsPayload(
            executive_summary=summary, highlights=highlights, priority_queue=queue
        )

        # Trend roll-up (keep <= 14 clean points)
        sorted_dates = sorted(self.by_date.keys())
        if len(sorted_dates) > 14:
            by_month: dict[str, Counter[str]] = defaultdict(Counter)
            for d_lbl, c_map in self.by_date.items():
                m_lbl = d_lbl[:7] if len(d_lbl) >= 7 and d_lbl != "Unknown" else "Unknown"
                by_month[m_lbl].update(c_map)
            trend_labels = sorted(by_month.keys())
            trend_pos = [by_month[m]["Positive"] for m in trend_labels]
            trend_neu = [by_month[m]["Neutral"] for m in trend_labels]
            trend_neg = [by_month[m]["Negative"] for m in trend_labels]
        else:
            trend_labels = sorted_dates
            trend_pos = [self.by_date[d]["Positive"] for d in trend_labels]
            trend_neu = [self.by_date[d]["Neutral"] for d in trend_labels]
            trend_neg = [self.by_date[d]["Negative"] for d in trend_labels]

        issue_labels = sorted(
            self.by_issue.keys(),
            key=lambda cat: sum(self.by_issue[cat].values()),
            reverse=True,
        )
        emo_order = ["Joy", "Trust", "Neutral", "Disappointment", "Frustration", "Anger"]
        rating_labels = [
            lbl for lbl in ("1★", "2★", "3★", "4★", "5★", "Unrated") if lbl in self.by_rating
        ] or ["1★", "2★", "3★", "4★", "5★"]

        charts = ChartData(
            sentiment_split={
                "Positive": self.sent_counts["Positive"],
                "Neutral": self.sent_counts["Neutral"],
                "Negative": self.sent_counts["Negative"],
            },
            sentiment_trend=SentimentTrendSeries(
                labels=trend_labels, positive=trend_pos, neutral=trend_neu, negative=trend_neg
            ),
            issue_categories=IssueBreakdownSeries(
                labels=issue_labels,
                positive=[self.by_issue[c]["Positive"] for c in issue_labels],
                neutral=[self.by_issue[c]["Neutral"] for c in issue_labels],
                negative=[self.by_issue[c]["Negative"] for c in issue_labels],
            ),
            emotion_distribution={e: self.emotion_counts[e] for e in emo_order},
            rating_vs_sentiment=RatingSentimentSeries(
                labels=rating_labels,
                positive=[self.by_rating[k]["Positive"] for k in rating_labels],
                neutral=[self.by_rating[k]["Neutral"] for k in rating_labels],
                negative=[self.by_rating[k]["Negative"] for k in rating_labels],
            ),
            confidence_histogram=HistogramSeries(
                labels=["40-55%", "55-70%", "70-80%", "80-90%", "90-100%"],
                counts=self.hist_bins,
            ),
        )
        return kpis, insights, charts
