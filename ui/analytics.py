"""Analytics page redesigned in FINNOVA layout with Plotly charts & summary stats."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.query_executor import QueryExecutor
from database.db_manager import QueryHistoryStore
from ui.styles import build_plotly_chart, render_page_header
from utils.helpers import compute_summary_stats, dataframe_to_csv_bytes, recommend_chart_type


PRESET_ANALYTICS_QUERIES = {
    "Revenue by Product Category": """SELECT p.category, ROUND(SUM(oi.quantity * oi.unit_price), 2) AS total_revenue, SUM(oi.quantity) AS units_sold
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.category
ORDER BY total_revenue DESC;""",
    "Orders by Payment Method": """SELECT payment_method, COUNT(*) AS payment_count
FROM payments
GROUP BY payment_method
ORDER BY payment_count DESC;""",
    "Customer Spending by City": """SELECT c.city, COUNT(DISTINCT o.order_id) AS order_count, ROUND(COALESCE(SUM(o.total_amount), 0), 2) AS total_revenue
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
GROUP BY c.city
ORDER BY total_revenue DESC;""",
    "Daily Order Revenue Trend": """SELECT order_date, COUNT(order_id) AS orders_placed, ROUND(SUM(total_amount), 2) AS daily_revenue
FROM orders
GROUP BY order_date
ORDER BY order_date ASC;""",
}


def render_analytics(
    executor: QueryExecutor,
    history_store: QueryHistoryStore,
) -> None:
    """Render FINNOVA-styled Analytics with Plotly bar/line/pie visualizations."""
    render_page_header(
        st,
        "Analytics",
        "Interactive Plotly visualizations, summary statistics, and CSV export for query outputs.",
        cta_label="+ Ask AI Assistant",
        cta_target_page="AI Query Assistant",
    )

    df: pd.DataFrame | None = st.session_state.get("latest_result_df")
    if df is None or df.empty:
        # Auto-load first preset so Analytics looks rich immediately
        res = executor.execute(PRESET_ANALYTICS_QUERIES["Revenue by Product Category"])
        if res.success:
            st.session_state["latest_result_df"] = res.df
            st.session_state["latest_result_question"] = "Revenue by Product Category"
            st.session_state["latest_chart_hint"] = res.recommended_chart
            df = res.df

    source_title: str = st.session_state.get("latest_result_question", "Analytics")
    chart_hint: str | None = st.session_state.get("latest_chart_hint")

    if df is not None and not df.empty:
        stats = compute_summary_stats(df)
        cols_k = st.columns(min(4, max(2, 1 + len(stats["numeric_summary"]))))
        with cols_k[0]:
            st.markdown(
                f'<div class="qs-light-card"><div style="font-size:0.78rem;color:#6B7280;font-weight:600;">Rows</div><div style="font-size:1.55rem;font-weight:800;color:#111827;margin-top:4px;">{stats["rows"]:,}</div><div style="font-size:0.74rem;color:#5B53F6;font-weight:600;">{stats["columns"]} columns</div></div>',
                unsafe_allow_html=True,
            )
        for idx, (col_name, metrics) in enumerate(list(stats["numeric_summary"].items())[:3], start=1):
            with cols_k[idx]:
                st.markdown(
                    f'<div class="qs-light-card"><div style="font-size:0.78rem;color:#6B7280;font-weight:600;">{col_name} (Sum)</div><div style="font-size:1.45rem;font-weight:800;color:#111827;margin-top:4px;">{metrics["sum"]:,.2f}</div><div style="font-size:0.74rem;color:#6B7280;">Avg {metrics["mean"]:,.2f} | Max {metrics["max"]:,.2f}</div></div>',
                    unsafe_allow_html=True,
                )

    with st.container(key="qs_dark_panel_analytics"):
        left_col, right_col = st.columns([1.0, 1.85])

        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;color:#F8FAFC;margin-bottom:0.55rem;'>Datasets & Presets</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_analytics"):
                for pname, psql in PRESET_ANALYTICS_QUERIES.items():
                    is_sel = source_title == pname
                    if st.button(
                        pname,
                        key=f"ana_preset_{pname}",
                        type="primary" if is_sel else "secondary",
                        use_container_width=True,
                    ):
                        res = executor.execute(psql)
                        if res.success:
                            st.session_state["latest_result_df"] = res.df
                            st.session_state["latest_result_question"] = pname
                            st.session_state["latest_chart_hint"] = res.recommended_chart
                            st.rerun()

                successful_history = [
                    r
                    for r in history_store.list_records(limit=10)
                    if r["execution_status"] == "success" and r.get("generated_sql")
                ]
                for rec in successful_history[:4]:
                    q_short = rec["original_question"][:34] + ("…" if len(rec["original_question"]) > 34 else "")
                    if st.button(
                        f"History #Q-{rec['id']:03d}: {q_short}",
                        key=f"ana_hist_{rec['id']}",
                        type="secondary",
                        use_container_width=True,
                    ):
                        res = executor.execute(rec["generated_sql"], chart_hint=rec.get("chart_type"))
                        if res.success:
                            st.session_state["latest_result_df"] = res.df
                            st.session_state["latest_result_question"] = rec["original_question"]
                            st.session_state["latest_chart_hint"] = res.recommended_chart
                            st.rerun()

        with right_col:
            with st.container(key="qs_purple_detail_analytics"):
                if df is None or df.empty:
                    st.info("Select a preset dataset or run a query first.")
                    return

                numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
                non_numeric_cols = [c for c in df.columns if c not in numeric_cols]
                if not numeric_cols or len(df.columns) < 2:
                    st.warning("This result set needs at least one category/date column and one numeric column.")
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    return

                recommended = recommend_chart_type(df, hint=chart_hint)
                if recommended == "none":
                    recommended = "bar"
                chart_options = ["bar", "line", "pie"]

                c1, c2, c3, c4 = st.columns([1.0, 1.2, 1.2, 0.9])
                with c1:
                    chart_type = st.selectbox(
                        "Chart",
                        chart_options,
                        index=chart_options.index(recommended) if recommended in chart_options else 0,
                    )
                with c2:
                    x_col = st.selectbox("X-Axis", non_numeric_cols or list(df.columns), index=0)
                with c3:
                    y_col = st.selectbox("Y-Axis", numeric_cols, index=0)
                with c4:
                    st.markdown("<div style='height:1.7rem'></div>", unsafe_allow_html=True)
                    st.download_button(
                        "CSV",
                        data=dataframe_to_csv_bytes(df),
                        file_name="querysense_analytics.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )

                fig = build_plotly_chart(
                    df,
                    chart_type=chart_type,
                    x_col=x_col,
                    y_col=y_col,
                    title=source_title,
                    dark_surface=True,
                )
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)

                with st.expander("Underlying Result Data"):
                    st.dataframe(df, use_container_width=True, hide_index=True)
