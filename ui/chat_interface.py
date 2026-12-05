"""AI Query Assistant redesigned in exact FINNOVA layout (hero view)."""

from __future__ import annotations

from typing import Any, Optional
import streamlit as st

from core.ambiguity_detector import AmbiguityDetector
from core.clarification_engine import ClarificationContext, ClarificationEngine
from core.gemini_client import GeminiClient
from core.llm_provider import LLMConfigurationError, LLMError
from core.nlp_processor import NLPProcessor
from core.query_executor import QueryExecutor
from core.sql_generator import SQLGenerator
from database.db_manager import QueryHistoryStore
from database.schema_inspector import SchemaInspector
from ui.styles import build_plotly_chart, render_finnova_kpi_row, render_page_header
from utils.config import AppConfig
from utils.helpers import dataframe_to_csv_bytes, format_duration_ms


QUICK_PROMPTS = [
    "Who is the best customer?",
    "Show recent orders.",
    "Which product is performing best?",
    "Show all customers from Jaipur.",
]


def _init_chat_state() -> None:
    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = []
    if "pending_clarification" not in st.session_state:
        st.session_state["pending_clarification"] = None
    if "ai_panel_tab" not in st.session_state:
        st.session_state["ai_panel_tab"] = "All Queries"
    if "ai_selected_item_id" not in st.session_state:
        st.session_state["ai_selected_item_id"] = "active_assistant"


def _run_sql_pipeline(
    original_question: str,
    confirmed_intent: str,
    clarification_question: Optional[str],
    clarification_selection: Optional[str],
    schema_prompt: str,
    sql_generator: SQLGenerator,
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> dict[str, Any]:
    """Generate, validate, execute, and record SQL for a confirmed intent."""
    try:
        gen_result = sql_generator.generate(
            confirmed_intent=confirmed_intent,
            schema_prompt_text=schema_prompt,
            original_question=original_question,
        )
    except LLMConfigurationError as exc:
        return {
            "role": "assistant",
            "type": "result",
            "original_question": original_question,
            "resolved_intent": confirmed_intent,
            "clarification_selection": clarification_selection,
            "setup_needed": True,
            "error": str(exc),
        }
    except LLMError as exc:
        history_store.add_record(
            original_question=original_question,
            clarification_question=clarification_question,
            clarification_selection=clarification_selection,
            resolved_intent=confirmed_intent,
            execution_status="failed",
            error_message=str(exc),
        )
        return {
            "role": "assistant",
            "type": "result",
            "original_question": original_question,
            "resolved_intent": confirmed_intent,
            "clarification_selection": clarification_selection,
            "setup_needed": False,
            "error": str(exc),
        }

    exec_result = executor.execute(
        gen_result.sql, chart_hint=gen_result.recommended_chart
    )

    history_store.add_record(
        original_question=original_question,
        clarification_question=clarification_question,
        clarification_selection=clarification_selection,
        resolved_intent=confirmed_intent,
        generated_sql=exec_result.executed_sql or gen_result.sql,
        explanation=gen_result.explanation,
        execution_status="success" if exec_result.success else "failed",
        error_message=exec_result.error_message,
        row_count=exec_result.row_count,
        execution_duration_ms=exec_result.execution_time_ms,
        chart_type=exec_result.recommended_chart,
    )

    if exec_result.success:
        st.session_state["workspace_sql"] = exec_result.executed_sql
        st.session_state["latest_result_df"] = exec_result.df
        st.session_state["latest_result_question"] = original_question
        st.session_state["latest_chart_hint"] = exec_result.recommended_chart

    return {
        "role": "assistant",
        "type": "result",
        "original_question": original_question,
        "resolved_intent": confirmed_intent,
        "clarification_selection": clarification_selection,
        "sql": exec_result.executed_sql or gen_result.sql,
        "explanation": gen_result.explanation,
        "tables_used": gen_result.tables_used,
        "success": exec_result.success,
        "df": exec_result.df,
        "row_count": exec_result.row_count,
        "execution_time_ms": exec_result.execution_time_ms,
        "recommended_chart": exec_result.recommended_chart,
        "chart_x": gen_result.chart_x,
        "chart_y": gen_result.chart_y,
        "is_empty": exec_result.is_empty,
        "error": exec_result.error_message,
        "setup_needed": False,
    }


def _handle_new_question(
    question: str,
    inspector: SchemaInspector,
    nlp_processor: NLPProcessor,
    ambiguity_detector: AmbiguityDetector,
    clarification_engine: ClarificationEngine,
    sql_generator: SQLGenerator,
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> None:
    """Process a fresh natural-language question through NLP -> Ambiguity -> SQL."""
    st.session_state["pending_clarification"] = None
    st.session_state["ai_selected_item_id"] = "active_assistant"
    st.session_state["chat_messages"].append({"role": "user", "content": question})

    schema_prompt = inspector.get_schema_prompt_text()
    valid_schema = inspector.get_valid_tables_and_columns()

    with st.status("Analyzing question & checking ambiguity...", expanded=True) as status:
        st.write("1. Extracting entities, filters, and schema references...")
        try:
            nlp_analysis = nlp_processor.analyze(
                question, schema_prompt_text=schema_prompt, valid_schema=valid_schema
            )
            st.write("2. Running Ambiguity Detection Engine...")
            ambiguity = ambiguity_detector.detect(
                question,
                schema_prompt_text=schema_prompt,
                nlp_analysis=nlp_analysis,
                valid_schema=valid_schema,
            )
        except LLMError as exc:
            status.update(label="AI Analysis Error", state="error")
            st.session_state["chat_messages"].append(
                {
                    "role": "assistant",
                    "type": "result",
                    "original_question": question,
                    "error": str(exc),
                    "setup_needed": isinstance(exc, LLMConfigurationError),
                }
            )
            return

        if ambiguity.is_ambiguous and ambiguity.options:
            status.update(label="Clarification Needed", state="complete")
            context = clarification_engine.create_context(question, ambiguity)
            st.session_state["pending_clarification"] = context
            st.session_state["chat_messages"].append(
                {
                    "role": "assistant",
                    "type": "clarification",
                    "context": context,
                    "reasons": ambiguity.ambiguity_reasons,
                }
            )
            return

        st.write("3. Intent is clear. Generating, validating & executing SQL...")
        confirmed_intent = ambiguity.clear_intent or question
        result_msg = _run_sql_pipeline(
            original_question=question,
            confirmed_intent=confirmed_intent,
            clarification_question=None,
            clarification_selection=None,
            schema_prompt=schema_prompt,
            sql_generator=sql_generator,
            executor=executor,
            history_store=history_store,
        )
        status.update(
            label="Query Complete" if result_msg.get("success") else "Attention Required",
            state="complete" if result_msg.get("success") else "error",
        )
        st.session_state["chat_messages"].append(result_msg)


def _resolve_clarification(
    context: ClarificationContext,
    option_idx: Optional[int],
    custom_text: Optional[str],
    inspector: SchemaInspector,
    clarification_engine: ClarificationEngine,
    sql_generator: SQLGenerator,
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> None:
    """Resolve pending ambiguity and run SQL generation + execution."""
    schema_prompt = inspector.get_schema_prompt_text()
    if option_idx is not None:
        resolved = clarification_engine.resolve_with_option(context, option_idx)
        selection_label = resolved.selected_option.label if resolved.selected_option else ""
    else:
        resolved = clarification_engine.resolve_with_custom_text(
            context, custom_text or "", schema_prompt_text=schema_prompt
        )
        selection_label = resolved.custom_clarification or ""

    st.session_state["pending_clarification"] = None

    with st.spinner("Generating, validating, and executing SQL..."):
        result_msg = _run_sql_pipeline(
            original_question=resolved.original_question,
            confirmed_intent=resolved.resolved_intent or resolved.original_question,
            clarification_question=resolved.clarification_question,
            clarification_selection=selection_label,
            schema_prompt=schema_prompt,
            sql_generator=sql_generator,
            executor=executor,
            history_store=history_store,
        )

    st.session_state["chat_messages"].append(
        {"role": "user", "content": f"Clarification: {selection_label}"}
    )
    st.session_state["chat_messages"].append(result_msg)
    st.rerun()


def render_chat_interface(
    config: AppConfig,
    gemini_client: GeminiClient,
    inspector: SchemaInspector,
    nlp_processor: NLPProcessor,
    ambiguity_detector: AmbiguityDetector,
    clarification_engine: ClarificationEngine,
    sql_generator: SQLGenerator,
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> None:
    """Render the FINNOVA-matched AI Query Assistant dashboard."""
    _init_chat_state()

    cta_clicked = render_page_header(
        st,
        "AI Query Assistant",
        "Ask natural-language questions, resolve ambiguities, and inspect validated SQL results.",
        cta_label="+ Clear Chat",
        show_back=True,
    )
    if cta_clicked:
        st.session_state["chat_messages"] = []
        st.session_state["pending_clarification"] = None
        st.session_state["ai_selected_item_id"] = "active_assistant"
        st.rerun()

    # 1. Top 4 KPI Cards Row (exact FINNOVA proportions)
    schemas = inspector.get_full_schema()
    total_tables = len(schemas)
    total_records = sum(s.row_count for s in schemas)
    table_counts = [(s.name, s.row_count) for s in schemas]
    stats = history_store.get_stats()
    all_records = history_store.list_records(limit=30)
    latencies = [
        float(r["execution_duration_ms"])
        for r in reversed(all_records)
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

    # 2. Middle Filter & Search Toolbar
    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    fc0, fc1, fc2, fc3, fc4 = st.columns([1.15, 1.35, 1.25, 1.3, 1.95])
    with fc1:
        table_filter = st.selectbox(
            "Table",
            ["All tables"] + [s.name for s in schemas],
            label_visibility="collapsed",
            key="ai_filter_table",
        )
    with fc2:
        status_filter = st.selectbox(
            "Status",
            ["All statuses", "Success", "Failed"],
            label_visibility="collapsed",
            key="ai_filter_status",
        )
    with fc3:
        st.selectbox(
            "Dialect",
            [f"SQLite (Read-Only)", f"Model: {gemini_client.model_name}"],
            label_visibility="collapsed",
            key="ai_filter_dialect",
        )
    with fc4:
        search_filter = st.text_input(
            "Search",
            placeholder="Filter recent queries...",
            label_visibility="collapsed",
            key="ai_filter_search",
        )

    active_filter_count = (
        (1 if table_filter != "All tables" else 0)
        + (1 if status_filter != "All statuses" else 0)
        + (1 if search_filter.strip() else 0)
    )
    with fc0:
        st.markdown(
            f'<div class="qs-filter-badge">Active filters <span class="qs-filter-dot">{active_filter_count}</span></div>',
            unsafe_allow_html=True,
        )

    # Apply filters to recent query list
    filtered_records = all_records
    if table_filter != "All tables":
        filtered_records = [
            r for r in filtered_records if table_filter.lower() in (r.get("generated_sql") or "").lower()
        ]
    if status_filter != "All statuses":
        filtered_records = [
            r for r in filtered_records if r["execution_status"].lower() == status_filter.lower()
        ]
    if search_filter.strip():
        kw = search_filter.strip().lower()
        filtered_records = [
            r
            for r in filtered_records
            if kw in (r.get("original_question") or "").lower()
            or kw in (r.get("generated_sql") or "").lower()
        ]

    # 3. Bottom Dark Navy Container (Left List + Right Purple Gradient AI Panel)
    with st.container(key="qs_dark_panel_ai"):
        # Floating white pill sub-tabs centered at top of dark panel
        clarified_cnt = sum(1 for r in filtered_records if r.get("clarification_selection"))
        executed_cnt = sum(1 for r in filtered_records if r["execution_status"] == "success")

        _, tab_center, _ = st.columns([1.4, 2.2, 1.4])
        with tab_center:
            with st.container(key="qs_dark_tabs_ai"):
                t1, t2, t3 = st.columns(3)
                tab_defs = [
                    ("All Queries", "All Queries"),
                    ("Clarified", f"Clarified ({clarified_cnt})"),
                    ("Executed", f"Executed ({executed_cnt})"),
                ]
                for col_w, (tab_key, tab_lbl) in zip((t1, t2, t3), tab_defs):
                    with col_w:
                        if st.button(
                            tab_lbl,
                            key=f"ai_subtab_{tab_key}",
                            type="primary" if st.session_state["ai_panel_tab"] == tab_key else "secondary",
                            use_container_width=True,
                        ):
                            st.session_state["ai_panel_tab"] = tab_key
                            st.rerun()

        active_subtab = st.session_state["ai_panel_tab"]
        if active_subtab == "Clarified":
            list_records = [r for r in filtered_records if r.get("clarification_selection")]
        elif active_subtab == "Executed":
            list_records = [r for r in filtered_records if r["execution_status"] == "success"]
        else:
            list_records = filtered_records

        left_col, right_col = st.columns([1.08, 1.78])

        # LEFT LIST PANEL
        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;color:#F8FAFC;margin-bottom:0.55rem;'>Recent Queries</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_ai"):
                is_active_mode = st.session_state["ai_selected_item_id"] == "active_assistant"
                if st.button(
                    "✦ Active AI Query Session\nAsk a question or resolve clarification",
                    key="ai_select_active_session",
                    type="primary" if is_active_mode else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["ai_selected_item_id"] = "active_assistant"
                    st.rerun()

                if list_records:
                    for rec in list_records[:5]:
                        is_sel = st.session_state["ai_selected_item_id"] == rec["id"]
                        status_txt = "Success" if rec["execution_status"] == "success" else "Failed"
                        dur_txt = format_duration_ms(rec.get("execution_duration_ms"))
                        q_short = rec["original_question"][:36] + ("…" if len(rec["original_question"]) > 36 else "")
                        if st.button(
                            f"#Q-{rec['id']:03d} • {q_short}\n{status_txt}  |  {rec['row_count']} rows  |  {dur_txt}",
                            key=f"ai_rec_item_{rec['id']}",
                            type="primary" if is_sel else "secondary",
                            use_container_width=True,
                        ):
                            st.session_state["ai_selected_item_id"] = rec["id"]
                            st.rerun()
                else:
                    st.caption("Sample prompts to try:")
                    for idx, qp in enumerate(QUICK_PROMPTS):
                        if st.button(
                            f"Ask: {qp}",
                            key=f"ai_qp_left_{idx}",
                            type="secondary",
                            use_container_width=True,
                        ):
                            st.session_state["queued_question"] = qp
                            st.rerun()

        # RIGHT PURPLE GRADIENT DETAIL PANEL
        with right_col:
            with st.container(key="qs_purple_detail_ai"):
                selected_id = st.session_state["ai_selected_item_id"]
                selected_hist = (
                    next((r for r in all_records if r["id"] == selected_id), None)
                    if isinstance(selected_id, int)
                    else None
                )

                # If user selected a historical query from the left list, show its details + quick replay
                if selected_hist is not None:
                    _render_selected_history_detail(selected_hist, executor)
                else:
                    _render_active_assistant_panel(
                        gemini_client=gemini_client,
                        inspector=inspector,
                        nlp_processor=nlp_processor,
                        ambiguity_detector=ambiguity_detector,
                        clarification_engine=clarification_engine,
                        sql_generator=sql_generator,
                        executor=executor,
                        history_store=history_store,
                    )

    # Check queued question (from Overview or left-panel quick prompt)
    queued = st.session_state.pop("queued_question", None)
    if queued and queued.strip():
        _handle_new_question(
            question=queued.strip(),
            inspector=inspector,
            nlp_processor=nlp_processor,
            ambiguity_detector=ambiguity_detector,
            clarification_engine=clarification_engine,
            sql_generator=sql_generator,
            executor=executor,
            history_store=history_store,
        )
        st.rerun()


def _render_selected_history_detail(rec: dict[str, Any], executor: QueryExecutor) -> None:
    """Render a selected query history entry inside the FINNOVA purple detail panel."""
    status_lbl = "Executed" if rec["execution_status"] == "success" else "Failed"
    st.markdown(
        f"""
        <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
          <div>
            <div style="font-size:0.74rem;opacity:0.84;">Query details</div>
            <div style="font-size:1.3rem;font-weight:800;">#Q-{rec['id']:03d} <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{status_lbl}</span></div>
          </div>
          <div>
            <div style="font-size:0.74rem;opacity:0.84;">Clarification</div>
            <div style="font-size:0.95rem;font-weight:700;">{rec.get('clarification_selection') or 'Direct Intent'}</div>
          </div>
          <div>
            <div style="font-size:0.74rem;opacity:0.84;">Timestamp</div>
            <div style="font-size:0.92rem;font-weight:600;">{rec['created_at']}</div>
          </div>
        </div>
        <div class="qs-glass-grid">
          <div class="qs-glass-card">
            <div class="qs-glass-val">{rec['row_count']} rows</div>
            <div class="qs-glass-lbl">Records returned</div>
          </div>
          <div class="qs-glass-card">
            <div class="qs-glass-val">{format_duration_ms(rec.get('execution_duration_ms'))}</div>
            <div class="qs-glass-lbl">Execution duration</div>
          </div>
          <div class="qs-glass-card">
            <div class="qs-glass-val">{rec.get('chart_type') or 'table'}</div>
            <div class="qs-glass-lbl">Recommended view</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f"**Question:** {rec['original_question']}")
    if rec.get("explanation"):
        st.caption(rec["explanation"])
    if rec.get("generated_sql"):
        st.code(rec["generated_sql"], language="sql")
    if rec.get("error_message"):
        st.error(rec["error_message"])

    c1, c2, c3 = st.columns(3)
    with c1:
        if rec.get("generated_sql") and st.button("Open in SQL Workspace", key=f"hist_ws_{rec['id']}", use_container_width=True):
            st.session_state["workspace_sql"] = rec["generated_sql"]
            st.session_state["nav_page"] = "SQL Workspace"
            st.rerun()
    with c2:
        if st.button("Back to Ask AI", key=f"hist_back_{rec['id']}", use_container_width=True):
            st.session_state["ai_selected_item_id"] = "active_assistant"
            st.rerun()
    with c3:
        if rec.get("generated_sql") and st.button("Re-run Query", key=f"hist_run_{rec['id']}", type="primary", use_container_width=True):
            res = executor.execute(rec["generated_sql"], chart_hint=rec.get("chart_type"))
            if res.success:
                st.session_state["hist_replay_res"] = res
                st.session_state["latest_result_df"] = res.df
                st.session_state["latest_result_question"] = rec["original_question"]
                st.session_state["latest_chart_hint"] = res.recommended_chart

    replay = st.session_state.get("hist_replay_res")
    if replay is not None and replay.success:
        st.dataframe(replay.df, use_container_width=True, hide_index=True)


def _render_active_assistant_panel(
    gemini_client: GeminiClient,
    inspector: SchemaInspector,
    nlp_processor: NLPProcessor,
    ambiguity_detector: AmbiguityDetector,
    clarification_engine: ClarificationEngine,
    sql_generator: SQLGenerator,
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> None:
    """Render the active conversational NL -> Clarification -> SQL -> Results panel."""
    messages = st.session_state.get("chat_messages", [])
    pending_ctx: Optional[ClarificationContext] = st.session_state.get("pending_clarification")

    latest_result = next(
        (m for m in reversed(messages) if m.get("role") == "assistant" and m.get("type") == "result"),
        None,
    )
    latest_user = next(
        (m for m in reversed(messages) if m.get("role") == "user"),
        None,
    )

    status_badge = (
        "Clarifying"
        if pending_ctx is not None
        else ("Validated" if (latest_result and latest_result.get("success")) else "Ready")
    )
    rows_str = f"{latest_result.get('row_count', 0)} rows" if latest_result and latest_result.get("success") else "—"
    time_str = format_duration_ms(latest_result.get("execution_time_ms")) if latest_result and latest_result.get("success") else "—"
    tables_str = ", ".join(latest_result.get("tables_used") or []) if latest_result else "5 available"
    if not tables_str:
        tables_str = "Read-Only"

    st.markdown(
        f"""
        <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
          <div>
            <div style="font-size:0.74rem;opacity:0.84;">QuerySense AI Panel</div>
            <div style="font-size:1.32rem;font-weight:800;">Natural Language → SQL <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{status_badge}</span></div>
          </div>
          <div>
            <div style="font-size:0.74rem;opacity:0.84;">AI Model</div>
            <div style="font-size:0.98rem;font-weight:700;">{gemini_client.model_name}</div>
          </div>
          <div>
            <div style="font-size:0.74rem;opacity:0.84;">Target DB</div>
            <div style="font-size:0.98rem;font-weight:700;">SQLite (Read-Only)</div>
          </div>
        </div>
        <div class="qs-glass-grid">
          <div class="qs-glass-card">
            <div class="qs-glass-val">{rows_str}</div>
            <div class="qs-glass-lbl">Query result rows</div>
          </div>
          <div class="qs-glass-card">
            <div class="qs-glass-val">{time_str}</div>
            <div class="qs-glass-lbl">Execution time</div>
          </div>
          <div class="qs-glass-card">
            <div class="qs-glass-val" style="font-size:0.96rem;">{tables_str}</div>
            <div class="qs-glass-lbl">Tables referenced</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not gemini_client.is_configured():
        st.warning(
            "Gemini API key not configured yet. Add `GEMINI_API_KEY` to `.env` to enable live SQL generation."
        )

    # Question Input Form (works cleanly inside the purple panel AND with st.chat_input below)
    with st.form(key="qs_purple_ask_form", clear_on_submit=True):
        in_col, btn_col = st.columns([3.4, 1.1])
        with in_col:
            typed_q = st.text_input(
                "Ask a question",
                placeholder="Ask naturally (e.g., Who is the best customer? or Show all customers from Jaipur.)",
                label_visibility="collapsed",
            )
        with btn_col:
            ask_submitted = st.form_submit_button("Ask AI", type="primary", use_container_width=True)

    # Quick prompt chips
    qp_cols = st.columns(len(QUICK_PROMPTS))
    for idx, qp in enumerate(QUICK_PROMPTS):
        with qp_cols[idx]:
            if st.button(qp, key=f"purple_qp_{idx}", use_container_width=True):
                st.session_state["queued_question"] = qp
                st.rerun()

    if ask_submitted and typed_q.strip():
        _handle_new_question(
            question=typed_q.strip(),
            inspector=inspector,
            nlp_processor=nlp_processor,
            ambiguity_detector=ambiguity_detector,
            clarification_engine=clarification_engine,
            sql_generator=sql_generator,
            executor=executor,
            history_store=history_store,
        )
        st.rerun()

    # Render conversation turns / active clarification / latest results
    if messages:
        st.markdown("---")

    for msg_idx, msg in enumerate(messages):
        if msg["role"] == "user":
            st.markdown(f"**You:** {msg['content']}")
            continue

        msg_type = msg.get("type")
        if msg_type == "clarification":
            ctx: ClarificationContext = msg["context"]
            reasons: list[str] = msg.get("reasons") or []
            reasons_html = " ".join(
                f'<span class="qs-pill qs-pill-warn" style="margin-right:4px;">{r}</span>'
                for r in reasons
            )
            st.markdown(
                f"""
                <div class="qs-clarify-box">
                  <div style="font-size:0.75rem;text-transform:uppercase;letter-spacing:0.06em;font-weight:700;opacity:0.88;">
                    Ambiguity Detected — Clarification Required
                  </div>
                  <div style="margin:6px 0;">{reasons_html}</div>
                  <div style="font-size:1rem;font-weight:700;">{ctx.clarification_question}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            is_active = pending_ctx is not None and pending_ctx is ctx
            if is_active:
                opt_cols = st.columns(min(2, max(1, len(ctx.options))))
                for opt_idx, opt in enumerate(ctx.options):
                    with opt_cols[opt_idx % len(opt_cols)]:
                        if st.button(
                            f"{opt.label}\n— {opt.description}",
                            key=f"clarify_opt_{msg_idx}_{opt_idx}",
                            use_container_width=True,
                        ):
                            _resolve_clarification(
                                context=ctx,
                                option_idx=opt_idx,
                                custom_text=None,
                                inspector=inspector,
                                clarification_engine=clarification_engine,
                                sql_generator=sql_generator,
                                executor=executor,
                                history_store=history_store,
                            )

                with st.form(key=f"custom_clarify_form_{msg_idx}"):
                    c_in, c_btn = st.columns([3.2, 1.3])
                    with c_in:
                        custom_val = st.text_input(
                            "Custom clarification",
                            placeholder="Or describe your exact intent...",
                            label_visibility="collapsed",
                        )
                    with c_btn:
                        submitted_custom = st.form_submit_button("Clarify", use_container_width=True)
                    if submitted_custom:
                        if not custom_val.strip():
                            st.warning("Please enter a clarification.")
                        else:
                            _resolve_clarification(
                                context=ctx,
                                option_idx=None,
                                custom_text=custom_val,
                                inspector=inspector,
                                clarification_engine=clarification_engine,
                                sql_generator=sql_generator,
                                executor=executor,
                                history_store=history_store,
                            )
            elif ctx.is_resolved:
                chosen_label = (
                    ctx.selected_option.label
                    if ctx.selected_option
                    else ctx.custom_clarification
                )
                st.caption(f"Confirmed interpretation: **{chosen_label}**")

        elif msg_type == "result":
            if msg.get("clarification_selection"):
                st.markdown(
                    f'<span class="qs-pill qs-pill-white">Confirmed Intent: {msg["resolved_intent"]}</span>',
                    unsafe_allow_html=True,
                )

            if msg.get("setup_needed"):
                st.warning(msg.get("error") or "Gemini API key setup required.")
                continue

            if msg.get("error") and not msg.get("success"):
                st.error(msg["error"])
                if msg.get("sql"):
                    st.code(msg["sql"], language="sql")
                continue

            if msg.get("explanation"):
                st.markdown(f"**Explanation:** {msg['explanation']}")

            with st.expander("Generated SQL Query", expanded=True):
                st.code(msg.get("sql", ""), language="sql")

            df = msg.get("df")
            if msg.get("is_empty"):
                st.info("The query ran successfully and returned 0 matching rows.")
            elif df is not None:
                st.dataframe(df, use_container_width=True, hide_index=True)
                chart_type = msg.get("recommended_chart", "none")
                if chart_type != "none":
                    fig = build_plotly_chart(
                        df,
                        chart_type=chart_type,
                        x_col=msg.get("chart_x"),
                        y_col=msg.get("chart_y"),
                        title=msg.get("original_question", "Query Result"),
                        dark_surface=True,
                    )
                    if fig is not None:
                        st.plotly_chart(fig, use_container_width=True, key=f"chart_{msg_idx}")

            # Footer actions bar inside purple panel
            f1, f2, f3 = st.columns(3)
            with f1:
                if st.button("SQL Workspace", key=f"open_ws_{msg_idx}", use_container_width=True):
                    st.session_state["workspace_sql"] = msg.get("sql", "")
                    st.session_state["nav_page"] = "SQL Workspace"
                    st.rerun()
            with f2:
                if df is not None and not msg.get("is_empty"):
                    st.download_button(
                        "Export CSV",
                        data=dataframe_to_csv_bytes(df),
                        file_name=f"querysense_result_{msg_idx}.csv",
                        mime="text/csv",
                        key=f"csv_dl_{msg_idx}",
                        use_container_width=True,
                    )
            with f3:
                if st.button("Open Analytics", key=f"open_ana_{msg_idx}", type="primary", use_container_width=True):
                    st.session_state["nav_page"] = "Analytics"
                    st.rerun()
