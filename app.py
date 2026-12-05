"""QuerySense – Smart Text-to-SQL System with Ambiguity Detection and Query Clarification."""

from __future__ import annotations

import streamlit as st

from core.ambiguity_detector import AmbiguityDetector
from core.clarification_engine import ClarificationEngine
from core.gemini_client import GeminiClient
from core.nlp_processor import NLPProcessor
from core.query_executor import QueryExecutor
from core.sql_generator import SQLGenerator
from core.sql_validator import SQLValidator
from database.db_manager import DatabaseManager, QueryHistoryStore
from database.schema_inspector import SchemaInspector
from ui import (
    inject_theme,
    render_analytics,
    render_chat_interface,
    render_database_explorer,
    render_overview,
    render_query_history,
    render_settings,
    render_sql_workspace,
    render_topbar,
)
from utils.config import get_config


NAV_SECTIONS = [
    "Overview",
    "SQL Workspace",
    "AI Query Assistant",
    "Analytics",
    "Query History",
    "Database Explorer",
    "Settings",
]


def main() -> None:
    st.set_page_config(
        page_title="QuerySense | Smart Text-to-SQL",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    inject_theme(st)

    config = get_config(reload_env=True)
    db_manager = DatabaseManager(config=config)
    db_manager.ensure_initialized()

    engine = db_manager.get_read_only_engine()
    inspector = SchemaInspector(engine)
    history_store = QueryHistoryStore(db_path=config.history_db_path)

    active_model = st.session_state.get("active_gemini_model", config.gemini_model)
    gemini_client = GeminiClient(
        api_key=config.gemini_api_key,
        model=active_model,
        config=config,
    )

    valid_schema = inspector.get_valid_tables_and_columns()
    validator = SQLValidator(
        valid_schema=valid_schema,
        dialect=db_manager.sqlglot_dialect,
        max_rows=config.max_query_rows,
    )
    executor = QueryExecutor(db_manager=db_manager, validator=validator)

    nlp_processor = NLPProcessor(llm_provider=gemini_client)
    ambiguity_detector = AmbiguityDetector(llm_provider=gemini_client)
    clarification_engine = ClarificationEngine(llm_provider=gemini_client)
    sql_generator = SQLGenerator(
        llm_provider=gemini_client,
        validator=validator,
        dialect_label=db_manager.prompt_dialect,
    )

    if "nav_page" not in st.session_state or st.session_state["nav_page"] not in NAV_SECTIONS:
        # Default to AI Query Assistant (mirrors FINNOVA's Invoices hero screen)
        st.session_state["nav_page"] = "AI Query Assistant"

    selected_page = st.session_state["nav_page"]
    stats = history_store.get_stats()

    render_topbar(
        config=config,
        selected_page=selected_page,
        badge_count=stats["total_queries"] or len(valid_schema),
        ai_ready=gemini_client.is_configured(),
    )

    with st.container(key=f"qs_page_{selected_page.lower().replace(' ', '_')}"):
        if selected_page == "Overview":
            render_overview(config, db_manager, inspector, history_store, gemini_client)
        elif selected_page == "AI Query Assistant":
            render_chat_interface(
                config=config,
                gemini_client=gemini_client,
                inspector=inspector,
                nlp_processor=nlp_processor,
                ambiguity_detector=ambiguity_detector,
                clarification_engine=clarification_engine,
                sql_generator=sql_generator,
                executor=executor,
                history_store=history_store,
            )
        elif selected_page == "Database Explorer":
            render_database_explorer(inspector)
        elif selected_page == "SQL Workspace":
            render_sql_workspace(validator, executor, history_store)
        elif selected_page == "Query History":
            render_query_history(history_store, executor)
        elif selected_page == "Analytics":
            render_analytics(executor, history_store)
        elif selected_page == "Settings":
            render_settings(config, db_manager, gemini_client)


if __name__ == "__main__":
    main()
