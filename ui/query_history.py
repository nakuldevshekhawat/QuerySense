"""Query History redesigned in FINNOVA split-panel layout."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.query_executor import QueryExecutor
from database.db_manager import QueryHistoryStore
from ui.styles import render_page_header
from utils.helpers import format_duration_ms


def render_query_history(
    history_store: QueryHistoryStore,
    executor: QueryExecutor,
) -> None:
    """Render FINNOVA-styled Query History with filter toolbar, dark left list, and purple detail panel."""
    render_page_header(
        st,
        "Query History",
        "Inspect past natural-language prompts, clarification selections, SQL, and execution timings.",
        cta_label="+ New AI Query",
        cta_target_page="AI Query Assistant",
    )

    records = history_store.list_records(limit=100)
    if not records:
        st.info("No queries have been recorded yet. Run a query in AI Query Assistant or SQL Workspace.")
        return

    # Filter toolbar matching FINNOVA middle row
    f0, f1, f2, f3 = st.columns([1.1, 1.3, 2.2, 1.0])
    with f1:
        status_filter = st.selectbox(
            "Status", ["All statuses", "Success", "Failed"], label_visibility="collapsed"
        )
    with f2:
        search_term = st.text_input(
            "Search", placeholder="Search questions, clarifications, or SQL...", label_visibility="collapsed"
        )
    with f3:
        if st.button("Clear History", use_container_width=True):
            history_store.clear_history()
            st.session_state.pop("qh_selected_id", None)
            st.rerun()

    filtered = records
    if status_filter != "All statuses":
        filtered = [r for r in filtered if r["execution_status"].lower() == status_filter.lower()]
    if search_term.strip():
        q = search_term.strip().lower()
        filtered = [
            r
            for r in filtered
            if q in (r["original_question"] or "").lower()
            or q in (r["generated_sql"] or "").lower()
            or q in (r["clarification_selection"] or "").lower()
        ]

    active_filters = (1 if status_filter != "All statuses" else 0) + (1 if search_term.strip() else 0)
    with f0:
        st.markdown(
            f'<div class="qs-filter-badge">Active filters <span class="qs-filter-dot">{active_filters}</span></div>',
            unsafe_allow_html=True,
        )

    if not filtered:
        st.warning("No history records match your current filter.")
        return

    if "qh_selected_id" not in st.session_state or all(r["id"] != st.session_state["qh_selected_id"] for r in filtered):
        st.session_state["qh_selected_id"] = filtered[0]["id"]

    with st.container(key="qs_dark_panel_history"):
        left_col, right_col = st.columns([1.05, 1.8])

        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;color:#F8FAFC;margin-bottom:0.55rem;'>Execution Log</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_history"):
                for r in filtered[:12]:
                    is_sel = st.session_state["qh_selected_id"] == r["id"]
                    q_txt = r["original_question"][:38] + ("…" if len(r["original_question"]) > 38 else "")
                    st_lbl = "Success" if r["execution_status"] == "success" else "Failed"
                    if st.button(
                        f"#Q-{r['id']:03d} • {q_txt}\n{st_lbl}  |  {r['row_count']} rows  |  {format_duration_ms(r['execution_duration_ms'])}",
                        key=f"qh_item_{r['id']}",
                        type="primary" if is_sel else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["qh_selected_id"] = r["id"]
                        st.rerun()

        entry = next((r for r in filtered if r["id"] == st.session_state["qh_selected_id"]), filtered[0])

        with right_col:
            with st.container(key="qs_purple_detail_history"):
                st_lbl = "Success" if entry["execution_status"] == "success" else "Failed"
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Query details</div>
                        <div style="font-size:1.32rem;font-weight:800;">#Q-{entry['id']:03d} <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{st_lbl}</span></div>
                      </div>
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Clarification</div>
                        <div style="font-size:0.95rem;font-weight:700;">{entry['clarification_selection'] or 'None required'}</div>
                      </div>
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Timestamp</div>
                        <div style="font-size:0.92rem;font-weight:600;">{entry['created_at']}</div>
                      </div>
                    </div>
                    <div class="qs-glass-grid">
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{entry['row_count']} rows</div>
                        <div class="qs-glass-lbl">Result count</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{format_duration_ms(entry['execution_duration_ms'])}</div>
                        <div class="qs-glass-lbl">Execution duration</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{entry.get('chart_type') or 'table'}</div>
                        <div class="qs-glass-lbl">Chart type</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.markdown(f"**Original Question:** {entry['original_question']}")
                if entry.get("resolved_intent"):
                    st.caption(f"Resolved Intent: {entry['resolved_intent']}")
                if entry.get("generated_sql"):
                    st.code(entry["generated_sql"], language="sql")
                if entry.get("explanation"):
                    st.caption(f"Explanation: {entry['explanation']}")
                if entry.get("error_message"):
                    st.error(entry["error_message"])

                b1, b2 = st.columns(2)
                with b1:
                    if entry.get("generated_sql") and st.button("Open in SQL Workspace", key="qh_open_ws", use_container_width=True):
                        st.session_state["workspace_sql"] = entry["generated_sql"]
                        st.session_state["nav_page"] = "SQL Workspace"
                        st.rerun()
                with b2:
                    if entry.get("generated_sql") and st.button("Re-run & View Results", key="qh_rerun", type="primary", use_container_width=True):
                        replay_res = executor.execute(entry["generated_sql"], chart_hint=entry.get("chart_type"))
                        if replay_res.success:
                            st.session_state["replay_df"] = replay_res.df
                            st.session_state["latest_result_df"] = replay_res.df
                            st.session_state["latest_result_question"] = entry["original_question"]
                            st.session_state["latest_chart_hint"] = replay_res.recommended_chart
                        else:
                            st.error(replay_res.error_message)

                if "replay_df" in st.session_state and st.session_state["replay_df"] is not None:
                    st.dataframe(st.session_state["replay_df"], use_container_width=True, hide_index=True)
