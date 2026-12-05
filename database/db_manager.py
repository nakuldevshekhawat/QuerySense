"""Database abstraction layer supporting SQLite now and PostgreSQL in the future."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from sqlalchemy import create_engine, desc, event, func, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from database.models import HistoryBase, QueryHistoryRecord
from database.sample_data import initialize_database
from utils.config import AppConfig, get_config


class DatabaseManager:
    """Manages analytical database engines and dialect abstraction."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or get_config()
        self._ro_engine: Optional[Engine] = None

    @property
    def backend(self) -> str:
        return self.config.db_backend

    @property
    def sqlglot_dialect(self) -> str:
        """Return the sqlglot dialect name matching the active backend."""
        return "postgres" if self.backend == "postgresql" else "sqlite"

    @property
    def prompt_dialect(self) -> str:
        """Human-readable SQL dialect name for LLM SQL generation."""
        return "PostgreSQL" if self.backend == "postgresql" else "SQLite"

    def ensure_initialized(self, force_recreate: bool = False) -> None:
        """Ensure the SQLite sample database exists and is populated."""
        if self.backend == "sqlite":
            initialize_database(self.config.sqlite_db_path, force_recreate=force_recreate)

    def get_read_only_engine(self) -> Engine:
        """Return a read-only SQLAlchemy Engine for safe analytical queries."""
        if self._ro_engine is not None:
            return self._ro_engine

        if self.backend == "postgresql":
            url = (
                f"postgresql+psycopg2://{self.config.postgres_user}:{self.config.postgres_password}"
                f"@{self.config.postgres_host}:{self.config.postgres_port}/{self.config.postgres_db}"
            )
            engine = create_engine(
                url,
                future=True,
                pool_pre_ping=True,
                connect_args={"options": "-c default_transaction_read_only=on"},
            )
            self._ro_engine = engine
            return engine

        self.ensure_initialized()
        db_path = Path(self.config.sqlite_db_path).resolve()

        def _connect_ro() -> sqlite3.Connection:
            uri = f"file:{db_path.as_posix()}?mode=ro"
            conn = sqlite3.connect(
                uri,
                uri=True,
                timeout=float(self.config.query_timeout_seconds),
                check_same_thread=False,
            )
            conn.execute("PRAGMA query_only = ON;")
            conn.execute("PRAGMA foreign_keys = ON;")
            return conn

        engine = create_engine("sqlite://", creator=_connect_ro, future=True)

        @event.listens_for(engine, "connect")
        def _enforce_ro(dbapi_conn, _record) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA query_only = ON;")
            cursor.close()

        self._ro_engine = engine
        return engine

    def test_connection(self) -> tuple[bool, str]:
        """Verify that the target database is reachable in read-only mode."""
        try:
            engine = self.get_read_only_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            info = self.config.get_database_display_info()
            return True, f"Connected ({info['backend']}: {info['target']})"
        except Exception as exc:
            return False, f"Database connection error: {exc}"

    def dispose(self) -> None:
        """Dispose cached SQLAlchemy engine."""
        if self._ro_engine is not None:
            self._ro_engine.dispose()
            self._ro_engine = None


class QueryHistoryStore:
    """Persistent SQLite-backed store for executed queries and analytics stats."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        cfg = get_config()
        self.db_path = Path(db_path or cfg.history_db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{self.db_path}", future=True)
        HistoryBase.metadata.create_all(self.engine)

    def add_record(
        self,
        original_question: str,
        execution_status: str,
        clarification_question: Optional[str] = None,
        clarification_selection: Optional[str] = None,
        resolved_intent: Optional[str] = None,
        generated_sql: Optional[str] = None,
        explanation: Optional[str] = None,
        error_message: Optional[str] = None,
        row_count: int = 0,
        execution_duration_ms: Optional[float] = None,
        chart_type: Optional[str] = None,
    ) -> int:
        """Persist a query execution entry and return its record ID."""
        with Session(self.engine) as session:
            record = QueryHistoryRecord(
                original_question=original_question,
                clarification_question=clarification_question,
                clarification_selection=clarification_selection,
                resolved_intent=resolved_intent,
                generated_sql=generated_sql,
                explanation=explanation,
                execution_status=execution_status,
                error_message=error_message,
                row_count=row_count,
                execution_duration_ms=execution_duration_ms,
                chart_type=chart_type,
                created_at=datetime.now(),
            )
            session.add(record)
            session.commit()
            return int(record.id)

    def list_records(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return query history entries ordered newest-first."""
        with Session(self.engine) as session:
            rows = (
                session.query(QueryHistoryRecord)
                .order_by(desc(QueryHistoryRecord.id))
                .limit(limit)
                .all()
            )
            return [
                {
                    "id": r.id,
                    "original_question": r.original_question,
                    "clarification_question": r.clarification_question,
                    "clarification_selection": r.clarification_selection,
                    "resolved_intent": r.resolved_intent,
                    "generated_sql": r.generated_sql,
                    "explanation": r.explanation,
                    "execution_status": r.execution_status,
                    "error_message": r.error_message,
                    "row_count": r.row_count,
                    "execution_duration_ms": r.execution_duration_ms,
                    "chart_type": r.chart_type,
                    "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                }
                for r in rows
            ]

    def get_stats(self) -> dict[str, int]:
        """Return total, successful, and failed query counts."""
        with Session(self.engine) as session:
            total = session.query(func.count(QueryHistoryRecord.id)).scalar() or 0
            success = (
                session.query(func.count(QueryHistoryRecord.id))
                .filter(QueryHistoryRecord.execution_status == "success")
                .scalar()
                or 0
            )
            failed = (
                session.query(func.count(QueryHistoryRecord.id))
                .filter(QueryHistoryRecord.execution_status == "failed")
                .scalar()
                or 0
            )
            return {
                "total_queries": int(total),
                "successful_queries": int(success),
                "failed_queries": int(failed),
            }

    def clear_history(self) -> None:
        """Delete all stored query history entries."""
        with Session(self.engine) as session:
            session.query(QueryHistoryRecord).delete()
            session.commit()
