"""SQL Workspace redesigned in FINNOVA layout."""

from __future__ import annotations

import streamlit as st

from core.query_executor import QueryExecutor
from core.sql_validator import SQLValidator
from database.db_manager import QueryHistoryStore
from ui.styles import build_plotly_chart, render_page_header
from utils.helpers import dataframe_to_csv_bytes, format_duration_ms


DEFAULT_WORKSPACE_SQL = """SELECT
    c.customer_id,
    c.name,
    c.city,
    COUNT(o.order_id) AS total_orders,
    ROUND(COALESCE(SUM(o.total_amount), 0), 2) AS total_spent
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
GROUP BY c.customer_id, c.name, c.city
ORDER BY total_spent DESC
LIMIT 10;"""


SAMPLE_SNIPPETS = {
    "Top Customers by Spending": DEFAULT_WORKSPACE_SQL,
    "Customers in Jaipur": "SELECT customer_id, name, email, city FROM customers WHERE LOWER(city) = 'jaipur' ORDER BY name;",
    "Revenue by Category": "SELECT p.category, ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.category ORDER BY revenue DESC;",
    "Payments Breakdown": "SELECT payment_method, payment_status, COUNT(*) AS count FROM payments GROUP BY payment_method, payment_status;",
}


def render_sql_workspace(
    validator: SQLValidator,
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> None:
    """Render FINNOVA-styled SQL Workspace with live validation and read-only execution."""
    render_page_header(
        st,
        "SQL Workspace",
        "Inspect generated SQL, verify AST read-only validation rules, and execute queries safely.",
        cta_label="+ Ask AI Assistant",
        cta_target_page="AI Query Assistant",
    )

    if "workspace_sql" not in st.session_state:
        st.session_state["workspace_sql"] = DEFAULT_WORKSPACE_SQL

    # Top validation summary strip
    current_sql = st.session_state["workspace_sql"]
    validation = validator.validate(current_sql)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        status_lbl = "Valid SELECT" if validation.is_valid else "Blocked"
        color = "#16A34A" if validation.is_valid else "#EF4444"
        st.markdown(
            f'<div class="qs-light-card"><div style="font-size:0.78rem;color:#6B7280;font-weight:600;">Validation</div><div style="font-size:1.35rem;font-weight:800;color:{color};margin-top:4px;">{status_lbl}</div></div>',
            unsafe_allow_html=True,
        )
    with k2:
        tables_cnt = len(validation.referenced_tables)
        st.markdown(
            f'<div class="qs-light-card"><div style="font-size:0.78rem;color:#6B7280;font-weight:600;">Tables Referenced</div><div style="font-size:1.35rem;font-weight:800;color:#111827;margin-top:4px;">{tables_cnt}</div></div>',
            unsafe_allow_html=True,
        )
    with k3:
        last_res = st.session_state.get("workspace_last_result")
        rows_v = str(last_res.row_count) if last_res and last_res.success else "—"
        st.markdown(
            f'<div class="qs-light-card"><div style="font-size:0.78rem;color:#6B7280;font-weight:600;">Rows Returned</div><div style="font-size:1.35rem;font-weight:800;color:#111827;margin-top:4px;">{rows_v}</div></div>',
            unsafe_allow_html=True,
        )
    with k4:
        dur_v = format_duration_ms(last_res.execution_time_ms) if last_res and last_res.success else "—"
        st.markdown(
            f'<div class="qs-light-card"><div style="font-size:0.78rem;color:#6B7280;font-weight:600;">Execution Time</div><div style="font-size:1.35rem;font-weight:800;color:#5B53F6;margin-top:4px;">{dur_v}</div></div>',
            unsafe_allow_html=True,
        )

    with st.container(key="qs_dark_panel_sql"):
        left_col, right_col = st.columns([1.05, 1.8])

        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;color:#F8FAFC;margin-bottom:0.55rem;'>SQL Snippets & Editor</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_sql"):
                for name, snippet in SAMPLE_SNIPPETS.items():
                    is_active = st.session_state["workspace_sql"].strip() == snippet.strip()
                    if st.button(
                        name,
                        key=f"ws_snip_{name}",
                        type="primary" if is_active else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["workspace_sql"] = snippet
                        st.rerun()

            sql_input = st.text_area(
                "SQL Query (Read-Only SELECT)",
                value=st.session_state["workspace_sql"],
                height=190,
                key="sql_workspace_editor",
            )
            st.session_state["workspace_sql"] = sql_input
            validation = validator.validate(sql_input)

            run_clicked = st.button("Execute Validated SQL", type="primary", use_container_width=True)

        with right_col:
            with st.container(key="qs_purple_detail_sql"):
                badge_txt = "AST Validated" if validation.is_valid else "Validation Blocked"
                tables_txt = ", ".join(validation.referenced_tables) or "None"
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">SQL Inspector</div>
                        <div style="font-size:1.3rem;font-weight:800;">Read-Only Query <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{badge_txt}</span></div>
                      </div>
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Tables</div>
                        <div style="font-size:0.96rem;font-weight:700;">{tables_txt}</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.code(
                    validation.sanitized_sql if validation.is_valid else (sql_input or "-- Empty query"),
                    language="sql",
                )

                if not validation.is_valid:
                    st.error(" ".join(validation.errors))
                elif validation.warnings:
                    st.caption(" ".join(validation.warnings))

                if run_clicked:
                    result = executor.execute(sql_input)
                    st.session_state["workspace_last_result"] = result
                    history_store.add_record(
                        original_question="[SQL Workspace Manual Run]",
                        resolved_intent="Direct SQL Workspace execution",
                        generated_sql=result.executed_sql,
                        explanation="Executed manually in SQL Workspace.",
                        execution_status="success" if result.success else "failed",
                        error_message=result.error_message,
                        row_count=result.row_count,
                        execution_duration_ms=result.execution_time_ms,
                        chart_type=result.recommended_chart,
                    )
                    if result.success:
                        st.session_state["latest_result_df"] = result.df
                        st.session_state["latest_result_question"] = "SQL Workspace Query"
                        st.session_state["latest_chart_hint"] = result.recommended_chart
                    st.rerun()

                last_result = st.session_state.get("workspace_last_result")
                if last_result is not None:
                    if not last_result.success:
                        st.error(f"Blocked / Failed: {last_result.error_message}")
                    elif last_result.is_empty:
                        st.info("Query executed successfully and returned 0 matching rows.")
                    else:
                        st.dataframe(last_result.df, use_container_width=True, hide_index=True)
                        fig = build_plotly_chart(
                            last_result.df,
                            last_result.recommended_chart,
                            title="Workspace Result Preview",
                            dark_surface=True,
                        )
                        if fig is not None:
                            st.plotly_chart(fig, use_container_width=True)

                        c1, c2 = st.columns(2)
                        with c1:
                            st.download_button(
                                "Export CSV",
                                data=dataframe_to_csv_bytes(last_result.df),
                                file_name="querysense_workspace.csv",
                                mime="text/csv",
                                use_container_width=True,
                            )
                        with c2:
                            if st.button("Open in Analytics", type="primary", use_container_width=True):
                                st.session_state["nav_page"] = "Analytics"
                                st.rerun()
