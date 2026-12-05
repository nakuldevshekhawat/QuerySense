"""Shared pytest fixtures for QuerySense test suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import pytest

from core.llm_provider import LLMProvider
from database.db_manager import DatabaseManager, QueryHistoryStore
from database.sample_data import initialize_database
from database.schema_inspector import SchemaInspector
from utils.config import AppConfig


class StubLLMProvider(LLMProvider):
    """Deterministic stub LLMProvider for offline unit tests."""

    provider_name = "StubProvider"

    def __init__(
        self,
        responses: dict[str, dict[str, Any]] | None = None,
        configured: bool = True,
        raise_exc: Exception | None = None,
    ) -> None:
        self.responses = responses or {}
        self._configured = configured
        self.raise_exc = raise_exc
        self.calls: list[str] = []

    @property
    def model_name(self) -> str:
        return "stub-flash"

    def is_configured(self) -> bool:
        return self._configured

    def generate_text(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
        json_mode: bool = False,
    ) -> str:
        self.calls.append(prompt)
        if self.raise_exc is not None:
            raise self.raise_exc
        return json.dumps(self.generate_json(prompt, system_instruction, temperature))

    def generate_json(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        self.calls.append(prompt)
        if self.raise_exc is not None:
            raise self.raise_exc
        for key, val in self.responses.items():
            if key.lower() in prompt.lower():
                return val
        return {}

    def test_connection(self) -> tuple[bool, str]:
        return self._configured, "Stub connection OK"

    def list_available_models(self) -> list[str]:
        return ["stub-flash"]


@pytest.fixture
def test_config(tmp_path: Path) -> AppConfig:
    db_file = tmp_path / "test_sample.db"
    hist_file = tmp_path / "test_history.db"
    initialize_database(db_file, force_recreate=True)
    return AppConfig(
        gemini_api_key="test-key-placeholder-for-mock",
        gemini_model="gemini-2.5-flash",
        db_backend="sqlite",
        sqlite_db_path=db_file,
        history_db_path=hist_file,
        max_query_rows=100,
    )


@pytest.fixture
def db_manager(test_config: AppConfig) -> DatabaseManager:
    mgr = DatabaseManager(config=test_config)
    yield mgr
    mgr.dispose()


@pytest.fixture
def schema_inspector(db_manager: DatabaseManager) -> SchemaInspector:
    return SchemaInspector(db_manager.get_read_only_engine())


@pytest.fixture
def history_store(test_config: AppConfig) -> QueryHistoryStore:
    return QueryHistoryStore(db_path=test_config.history_db_path)
