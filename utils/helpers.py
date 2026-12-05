"""Shared helper functions for formatting, sanitization, CSV export, and charts."""

from __future__ import annotations

import re
from typing import Any, Optional
import pandas as pd


def sanitize_error_message(message: str, secret: str = "") -> str:
    """Remove any accidental API key or sensitive token from error messages."""
    cleaned = str(message)
    if secret and len(secret) > 4:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    # Redact common Google API key patterns (AIza...)
    cleaned = re.sub(r"AIza[0-9A-Za-z\-_]{20,}", "[REDACTED_KEY]", cleaned)
    return cleaned


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Convert a DataFrame to UTF-8 CSV bytes for download."""
    return df.to_csv(index=False).encode("utf-8")


def format_duration_ms(duration_ms: Optional[float]) -> str:
    """Format millisecond duration cleanly."""
    if duration_ms is None:
        return "—"
    if duration_ms < 1000:
        return f"{duration_ms:.1f} ms"
    return f"{duration_ms / 1000:.2f} s"


def recommend_chart_type(df: pd.DataFrame, hint: Optional[str] = None) -> str:
    """Determine the best Plotly chart type ('bar', 'line', 'pie', or 'none') for a DataFrame."""
    if df is None or df.empty or len(df.columns) < 2:
        return "none"

    valid_hints = {"bar", "line", "pie"}
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    non_numeric_cols = [c for c in df.columns if c not in numeric_cols]

    if not numeric_cols:
        return "none"

    if hint and hint.lower() in valid_hints:
        if hint.lower() == "pie" and len(df) <= 10 and non_numeric_cols:
            return "pie"
        if hint.lower() in {"bar", "line"}:
            return hint.lower()

    # Detect date/time column for line chart
    for col in non_numeric_cols:
        col_lower = col.lower()
        if any(tok in col_lower for tok in ("date", "month", "year", "day", "week", "time")):
            return "line"

    if non_numeric_cols:
        if len(df) <= 6 and any("share" in c.lower() or "count" in c.lower() or "status" in non_numeric_cols[0].lower() or "method" in non_numeric_cols[0].lower() or "category" in non_numeric_cols[0].lower() for c in df.columns):
            return "pie"
        return "bar"

    return "none"


def extract_json_block(text: str) -> str:
    """Extract JSON content from a potentially markdown-fenced LLM response."""
    stripped = text.strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped, re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    # Fallback: find outermost { ... }
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1]
    return stripped


def compute_summary_stats(df: pd.DataFrame) -> dict[str, Any]:
    """Compute concise summary statistics for numeric columns in a result DataFrame."""
    if df is None or df.empty:
        return {"rows": 0, "columns": 0, "numeric_summary": {}}
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    summary: dict[str, dict[str, float]] = {}
    for col in numeric_cols[:4]:
        series = df[col].dropna()
        if not series.empty:
            summary[col] = {
                "min": float(series.min()),
                "max": float(series.max()),
                "mean": float(series.mean()),
                "sum": float(series.sum()),
            }
    return {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "numeric_summary": summary,
    }
