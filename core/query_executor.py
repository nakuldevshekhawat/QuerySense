"""Safe Query Execution Engine: validates, executes read-only SQL, and prepares results."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional
import pandas as pd
from sqlalchemy import text

from core.sql_validator import SQLValidator, ValidationResult
from database.db_manager import DatabaseManager
from utils.helpers import compute_summary_stats, recommend_chart_type


@dataclass
class QueryExecutionResult:
    """Complete outcome of validating and running an SQL query."""

    success: bool
    df: pd.DataFrame = field(default_factory=pd.DataFrame)
    row_count: int = 0
    execution_time_ms: float = 0.0
    executed_sql: str = ""
    validation: Optional[ValidationResult] = None
    recommended_chart: str = "none"
    summary_stats: dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    is_empty: bool = False


class QueryExecutor:
    """Validates SQL strictly and executes it against a read-only database engine."""

    def __init__(self, db_manager: DatabaseManager, validator: SQLValidator) -> None:
        self.db_manager = db_manager
        self.validator = validator

    def execute(
        self, sql: str, chart_hint: Optional[str] = None
    ) -> QueryExecutionResult:
        """Validate and run an SQL SELECT query safely."""
        validation = self.validator.validate(sql)
        if not validation.is_valid:
            return QueryExecutionResult(
                success=False,
                executed_sql=sql.strip(),
                validation=validation,
                error_message=" ".join(validation.errors),
            )

        sanitized_sql = validation.sanitized_sql
        engine = self.db_manager.get_read_only_engine()

        start = time.perf_counter()
        try:
            with engine.connect() as conn:
                df = pd.read_sql_query(text(sanitized_sql), conn)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return QueryExecutionResult(
                success=False,
                executed_sql=sanitized_sql,
                execution_time_ms=round(elapsed_ms, 2),
                validation=validation,
                error_message=f"Database execution failed: {exc}",
            )

        row_count = int(len(df))
        is_empty = row_count == 0
        rec_chart = recommend_chart_type(df, hint=chart_hint)
        stats = compute_summary_stats(df)

        return QueryExecutionResult(
            success=True,
            df=df,
            row_count=row_count,
            execution_time_ms=round(elapsed_ms, 2),
            executed_sql=sanitized_sql,
            validation=validation,
            recommended_chart=rec_chart,
            summary_stats=stats,
            is_empty=is_empty,
        )
