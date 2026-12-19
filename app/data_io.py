"""Pandas + openpyxl CSV/Excel ingestion and CSV export utilities."""

from __future__ import annotations

import io
from datetime import date
from typing import Any

import pandas as pd

from app.schemas import AnalyzedReview

TEXT_COLUMN_CANDIDATES = (
    "review_text",
    "review_body",
    "customer_review",
    "customer_feedback",
    "review",
    "reviews",
    "feedback",
    "comment",
    "comments",
    "description",
    "message",
    "body",
    "content",
    "text",
    "tweet",
    "sentence",
    "opinion",
    "notes",
    "summary",
)
EXCLUDE_TEXT_SUBSTRINGS = (
    "_id",
    " id",
    "date",
    "time",
    "url",
    "link",
    "email",
    "phone",
    "sku",
    "order",
)
RATING_COLUMN_CANDIDATES = ("star_rating", "rating", "stars", "score", "rate")
DATE_COLUMN_CANDIDATES = ("review_date", "created_at", "posted_at", "timestamp", "date")
PRODUCT_COLUMN_CANDIDATES = ("product_name", "product", "item", "category", "sku", "title", "brand")


def _find_column(
    columns: list[str],
    candidates: tuple[str, ...],
    exclude_substrings: tuple[str, ...] = (),
) -> str | None:
    lower_map = {col.strip().lower(): col for col in columns}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    for cand in candidates:
        for col in columns:
            col_l = col.strip().lower()
            if exclude_substrings and any(ex in col_l for ex in exclude_substrings):
                continue
            if cand in col_l:
                return col
    return None


def _read_csv_flexible(content: bytes) -> pd.DataFrame:
    """Read CSV bytes across common encodings and delimiters (fast C comma parser first)."""
    last_err: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=encoding)
            if len(df.columns) > 1:
                return df
            # Single column may mean semicolon/tab delimiter — try auto-sniffing
            sniffed = pd.read_csv(io.BytesIO(content), encoding=encoding, sep=None, engine="python")
            if len(sniffed.columns) > len(df.columns):
                return sniffed
            return df
        except Exception as exc:
            last_err = exc
    if last_err is not None:
        raise last_err
    raise ValueError("Could not decode the uploaded CSV file.")


def _parse_rating(value: Any) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        num = round(float(str(value).strip().split()[0]))
        return num if 1 <= num <= 5 else None
    except (ValueError, IndexError, TypeError):
        return None


def _parse_date(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return date.today().isoformat()
    try:
        ts = pd.to_datetime(value, errors="coerce")
        if pd.isna(ts):
            return date.today().isoformat()
        return str(ts.strftime("%Y-%m-%d"))
    except (ValueError, TypeError):
        return date.today().isoformat()


def _extract_columns(
    filename: str,
    content: bytes,
    max_rows: int = 1_000_000,
) -> tuple[list[str], list[int | None], list[str], list[str], dict[str, str | None], int]:
    """Fast vectorized CSV/Excel parsing returning parallel column lists."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    buffer = io.BytesIO(content)

    if ext == "csv":
        df = _read_csv_flexible(content)
    elif ext == "xlsx":
        df = pd.read_excel(buffer, engine="openpyxl")
    elif ext == "xls":
        try:
            df = pd.read_excel(buffer, engine="openpyxl")
        except Exception as exc:
            raise ValueError(
                "Legacy .xls binary format is not supported. Please save the file as .xlsx or .csv and re-upload."
            ) from exc
    else:
        raise ValueError("Unsupported file format. Please upload a .csv or .xlsx file.")

    if df.empty:
        raise ValueError("The uploaded file contains no rows.")

    columns = [str(c).strip() for c in df.columns]
    df.columns = columns

    text_col = _find_column(
        columns,
        TEXT_COLUMN_CANDIDATES,
        exclude_substrings=EXCLUDE_TEXT_SUBSTRINGS,
    )
    if text_col is None:
        # Sample first 5,000 rows for fast longest-text heuristic
        sample_df = df.head(5000)
        best_col: str | None = None
        best_len = 0.0
        for col in columns:
            col_l = col.lower()
            if any(ex in col_l for ex in EXCLUDE_TEXT_SUBSTRINGS):
                continue
            series = sample_df[col].dropna().astype(str)
            if not series.empty:
                avg_len = float(series.str.len().mean())
                if avg_len > best_len:
                    best_len = avg_len
                    best_col = col
        text_col = best_col

    if text_col is None:
        raise ValueError("Could not detect a review text column in the uploaded file.")

    rating_col = _find_column(columns, RATING_COLUMN_CANDIDATES)
    date_col = _find_column(columns, DATE_COLUMN_CANDIDATES)
    product_col = _find_column(columns, PRODUCT_COLUMN_CANDIDATES)

    detected: dict[str, str | None] = {
        "text": text_col,
        "rating": rating_col,
        "date": date_col,
        "product": product_col,
    }

    total_rows_in_file = len(df)
    sliced = df.head(max_rows)

    # Filter out blank/NaN text rows vectorized
    raw_text_series = sliced[text_col]
    valid_mask = raw_text_series.notna()
    cleaned_text = raw_text_series.astype(str).str.strip()
    valid_mask = valid_mask & (cleaned_text.str.len() >= 2)
    filtered = sliced.loc[valid_mask]
    texts = cleaned_text.loc[valid_mask].tolist()

    if not texts:
        raise ValueError(f"Column '{text_col}' contained no valid review text rows.")

    # Vectorized rating parsing
    if rating_col is not None:
        num_series = pd.to_numeric(
            filtered[rating_col].astype(str).str.extract(r"(-?\d+(?:\.\d+)?)")[0],
            errors="coerce",
        )
        ratings: list[int | None] = [
            round(v) if pd.notna(v) and 1 <= round(v) <= 5 else None for v in num_series.tolist()
        ]
    else:
        ratings = [None] * len(texts)

    # Vectorized date parsing
    today_iso = date.today().isoformat()
    if date_col is not None:
        dt_series = pd.to_datetime(filtered[date_col], errors="coerce")
        dates: list[str] = dt_series.dt.strftime("%Y-%m-%d").fillna(today_iso).tolist()
    else:
        dates = [today_iso] * len(texts)

    # Vectorized product parsing
    if product_col is not None:
        prod_series = filtered[product_col]
        products: list[str] = [
            str(v).strip() or "Uploaded Product" if pd.notna(v) else "Uploaded Product"
            for v in prod_series.tolist()
        ]
    else:
        products = ["Uploaded Product"] * len(texts)

    return texts, ratings, dates, products, detected, total_rows_in_file


def parse_upload_columns(
    filename: str,
    content: bytes,
    max_rows: int = 1_000_000,
) -> tuple[list[str], list[int | None], list[str], list[str], dict[str, str | None], int]:
    """Public helper returning columnar lists for high-speed batch processing."""
    return _extract_columns(filename=filename, content=content, max_rows=max_rows)


def parse_upload_file(
    filename: str,
    content: bytes,
    max_rows: int = 1_000_000,
) -> tuple[list[dict[str, Any]], dict[str, str | None]]:
    """Parse uploaded CSV or Excel file into normalized review dictionaries."""
    texts, ratings, dates, products, detected, _ = _extract_columns(
        filename=filename,
        content=content,
        max_rows=max_rows,
    )
    rows = [
        {"text": t, "rating": r, "date": d, "product": p}
        for t, r, d, p in zip(texts, ratings, dates, products, strict=True)
    ]
    return rows, detected


def export_reviews_csv(reviews: list[AnalyzedReview]) -> bytes:
    """Serialize analyzed reviews to UTF-8 CSV bytes for download."""
    records = [
        {
            "id": r.id,
            "date": r.date,
            "product": r.product,
            "rating": r.rating if r.rating is not None else "",
            "sentiment": r.sentiment,
            "score": r.score,
            "confidence": r.confidence,
            "emotion": r.emotion,
            "issue_category": r.issue_category,
            "keywords": ", ".join(r.keywords),
            "review_text": r.text,
            "suggested_reply": r.suggested_reply,
            "engine": r.engine,
        }
        for r in reviews
    ]
    df = pd.DataFrame(records)
    output = io.StringIO()
    df.to_csv(output, index=False)
    return output.getvalue().encode("utf-8")
