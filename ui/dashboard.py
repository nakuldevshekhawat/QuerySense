"""Overview page redesigned in exact FINNOVA layout for QuerySense."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.gemini_client import GeminiClient
from database.db_manager import DatabaseManager, QueryHistoryStore
from database.schema_inspector import SchemaInspector
from ui.styles import render_finnova_kpi_row, render_page_header
from utils.config import AppConfig
from utils.helpers import format_duration_ms


EXAMPLE_QUESTIONS = [
    ("Ambiguous • Customer", "Who is the best customer?"),
    ("Ambiguous • Time Range", "Show recent orders."),
    ("Ambiguous • Product", "Which product is performing best?"),
    ("Clear • City Filter", "Show all customers from Jaipur."),
    ("Clear • Aggregation", "Show total revenue by product category."),
    ("Clear • Payments", "Count orders by payment method."),
]


def render_overview(
    config: AppConfig,
    db_manager: DatabaseManager,
    inspector: SchemaInspector,
    history_store: QueryHistoryStore,
    gemini_client: GeminiClient,
) -> None:
    """Render the FINNOVA-styled Overview dashboard."""
    render_page_header(
        st,
        "Overview",
        "Database footprint, AI readiness, and quick-start natural-language prompts.",
        cta_label="+ Ask AI Question",
        cta_target_page="AI Query Assistant",
        show_back=False,
    )

    schemas = inspector.get_full_schema()
    total_tables = len(schemas)
    total_records = sum(t.row_count for t in schemas)
    table_counts = [(s.name, s.row_count) for s in schemas]
    stats = history_store.get_stats()
    recent = history_store.list_records(limit=12)
    latencies = [
        float(r["execution_duration_ms"])
        for r in reversed(recent)
        if r.get("execution_duration_ms") is not None
    ]

    render_finnova_kpi_row(
        st,
        total_tables=total_tables,
        total_records=total_records,
        total_queries=stats["total_queries"],
        successful_queries=stats["successful_queries"],
        table_counts=table_counts,
        recent_latencies=latencies,
        active_model=gemini_client.model_name,
        db_backend=config.get_database_display_info()["backend"],
    )

    db_ok, db_msg = db_manager.test_connection()
    ai_ready = gemini_client.is_configured()

    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    f1, f2, f3, f4 = st.columns([1.2, 1.5, 1.5, 1.5])
    with f1:
        st.markdown(
            f'<div class="qs-filter-badge">System status <span class="qs-filter-dot">{total_tables}</span></div>',
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            f'<span class="qs-pill {"qs-pill-success" if db_ok else "qs-pill-error"}">● {"SQLite Connected (RO)" if db_ok else db_msg}</span>',
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            f'<span class="qs-pill {"qs-pill-success" if ai_ready else "qs-pill-warn"}">● {gemini_client.model_name if ai_ready else "API Key Required"}</span>',
            unsafe_allow_html=True,
        )
    with f4:
        st.markdown(
            f'<span class="qs-pill qs-pill-white" style="border:1px solid #ECEEF5;">Failed Queries: {stats["failed_queries"]}</span>',
            unsafe_allow_html=True,
        )

    with st.container(key="qs_dark_panel_overview"):
        left_col, right_col = st.columns([1.05, 1.75])

        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;margin-bottom:0.55rem;color:#F8FAFC;'>Quick-Start Prompts</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_overview"):
                for idx, (tag, q) in enumerate(EXAMPLE_QUESTIONS):
                    if st.button(
                        f"{q}\n{tag}",
                        key=f"ov_ex_{idx}",
                        type="primary" if idx == 0 else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["queued_question"] = q
                        st.session_state["nav_page"] = "AI Query Assistant"
                        st.rerun()

        with right_col:
            with st.container(key="qs_purple_detail_overview"):
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
                      <div>
                        <div style="font-size:0.75rem;opacity:0.82;">System Overview</div>
                        <div style="font-size:1.35rem;font-weight:800;">QuerySense Engine <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{'Active' if ai_ready else 'Setup Needed'}</span></div>
                      </div>
                      <div>
                        <div style="font-size:0.75rem;opacity:0.82;">Model</div>
                        <div style="font-size:1.05rem;font-weight:700;">{gemini_client.model_name}</div>
                      </div>
                      <div>
                        <div style="font-size:0.75rem;opacity:0.82;">Security</div>
                        <div style="font-size:1.05rem;font-weight:700;">AST + Read-Only</div>
                      </div>
                    </div>
                    <div class="qs-glass-grid">
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{total_tables} Tables</div>
                        <div class="qs-glass-lbl">customers, orders, products, items, payments</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{total_records:,} Rows</div>
                        <div class="qs-glass-lbl">Deterministic sample dataset</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{stats['successful_queries']} / {stats['total_queries']}</div>
                        <div class="qs-glass-lbl">Successful vs total executed</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.markdown("**Recent Query Activity**")
                if not recent:
                    st.info("No queries executed yet. Pick any quick-start prompt on the left to test ambiguity detection.")
                else:
                    rows = [
                        {
                            "Time": r["created_at"],
                            "Question": r["original_question"],
                            "Clarification": r["clarification_selection"] or "—",
                            "Status": r["execution_status"].upper(),
                            "Rows": r["row_count"],
                            "Duration": format_duration_ms(r["execution_duration_ms"]),
                        }
                        for r in recent[:6]
                    ]
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

                b1, b2 = st.columns([1.2, 1.0])
                with b1:
                    if st.button("Explore Schema", key="ov_btn_db", use_container_width=True):
                        st.session_state["nav_page"] = "Database Explorer"
                        st.rerun()
                with b2:
                    if st.button("Open AI Assistant", key="ov_btn_ai", type="primary", use_container_width=True):
                        st.session_state["nav_page"] = "AI Query Assistant"
                        st.rerun()
