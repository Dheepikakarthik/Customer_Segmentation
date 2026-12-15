"""Streamlit dashboard UI for customer segmentation, spending analysis, and RFM reporting."""

from __future__ import annotations

import html
import io
from datetime import datetime
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import shop
from churn import render_churn
from insights import render_insights
from keeper_pages import render_discount_analysis, render_shop_manager, order_alert, toast_new_orders
from mapping import column_controls
from ui import inject_theme
from views import (DEFS, PURPLES, UPLOAD_TYPES, read_upload, axis_label, banner, card_head, empty_state, icon, kpi_card, money, section,
                   howto, plain, sidebar_footer, sidebar_header, store_csv, welcome)

from analytics import (
    SEGMENT_COLORS,
    build_customer_features,
    build_summary_report_text,
    clean_sales_dataframe,
    compute_category_breakdown,
    compute_rfm_analysis,
    compute_spending_metrics,
    detect_categorical_columns,
    detect_column,
    format_currency,
    merge_segmentation_and_rfm,
    segment_customers_kmeans,
    summarize_segments,
)


INK = "#1d1456"
VIOLET = "#7c4dd8"
GRID_COLOR = "#ece6fb"
TEXT_COLOR = INK
ACCENT_PALETTE = ["#7c4dd8", "#6fcfc8", "#f8c98e", "#b9a2f2", "#8fb7f0", "#f08f8f"]


def _style_dark_chart(fig: go.Figure) -> go.Figure:
    """Light lavender Plotly styling (name kept so every page keeps working)."""
    fig.update_layout(
        template="plotly_white",
        colorway=ACCENT_PALETTE,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT_COLOR, family="Plus Jakarta Sans, sans-serif"),
        title_font=dict(color=INK, size=16),
        legend=dict(bgcolor="rgba(255,255,255,0)", borderwidth=0),
        margin=dict(l=20, r=20, t=50, b=25),
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, linecolor=GRID_COLOR)
    fig.update_yaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, linecolor=GRID_COLOR)
    return fig


def _build_demo_dataset() -> pd.DataFrame:
    """Create a small sample Indian retail sales dataset when no CSV is uploaded."""
    return pd.DataFrame(
        {
            "Order ID": [f"ORD-{1000 + i}" for i in range(24)],
            "Order Date": pd.date_range("2026-01-05", periods=24, freq="12D").strftime("%Y-%m-%d"),
            "Customer ID": [
                "CUST-01", "CUST-02", "CUST-03", "CUST-04", "CUST-05", "CUST-06",
                "CUST-01", "CUST-02", "CUST-03", "CUST-07", "CUST-08", "CUST-01",
                "CUST-02", "CUST-04", "CUST-05", "CUST-09", "CUST-10", "CUST-01",
                "CUST-03", "CUST-06", "CUST-07", "CUST-11", "CUST-12", "CUST-02",
            ],
            "Category": [
                "Electronics", "Fashion", "Home", "Electronics", "Grocery", "Beauty",
                "Electronics", "Fashion", "Home", "Grocery", "Beauty", "Electronics",
                "Home", "Fashion", "Grocery", "Beauty", "Fashion", "Electronics",
                "Home", "Beauty", "Grocery", "Fashion", "Home", "Electronics",
            ],
            "Gender": [
                "Female", "Male", "Female", "Male", "Female", "Female",
                "Female", "Male", "Female", "Male", "Female", "Female",
                "Male", "Male", "Female", "Female", "Male", "Female",
                "Female", "Female", "Male", "Male", "Female", "Male",
            ],
            "Sales": [
                12500, 4200, 7800, 9500, 1800, 2600,
                15400, 5100, 6200, 2100, 1400, 18200,
                4900, 3100, 2400, 1950, 3400, 21000,
                8400, 2800, 1750, 950, 1200, 6300,
            ],
        }
    )


def _load_source_dataframe() -> pd.DataFrame | None:
    """Load CSV from sidebar uploader, default path, or optional demo dataset."""
    st.sidebar.subheader("Data source")
    live = shop.sales_frame()
    options = ["Shop entries", "Upload CSV"]
    st.session_state.setdefault("data_source", options[0] if not live.empty else options[1])
    source = st.sidebar.segmented_control("Analyse", options, key="data_source", label_visibility="collapsed") or options[0]
    if source == options[0]:
        if live.empty:
            st.info("No sales have been recorded yet. Open **Shop Manager** to add products and sales, "
                    "or switch to **Upload CSV** in the sidebar.")
            return None
        st.sidebar.success(f"Using your {len(live):,} recorded sales")
        return live

    st.sidebar.file_uploader("Upload sales file (CSV or Excel)", type=UPLOAD_TYPES, key="side_csv", on_change=store_csv, args=("side_csv",))

    if st.session_state.get("csv"):
        try:
            df = read_upload(st.session_state["csv"], st.session_state.get("csv_name", ""))
            st.sidebar.success(f"Loaded {st.session_state.get('csv_name') or 'your file'}")
            st.sidebar.button("Remove this file", key="remove_file", icon=":material/close:",
                              on_click=lambda: st.session_state.update(csv=None, csv_name=""))
            return df
        except Exception as exc:
            st.error(f"Could not read that file: {exc}. Please upload a .csv or .xlsx file.")

    data_path = Path("data/store_sales_india.csv")
    if data_path.exists():
        try:
            df = pd.read_csv(data_path)
            st.sidebar.success("Default CSV loaded")
            return df
        except Exception as exc:
            st.error(f"Error loading default dataset: {exc}")
            return None

    use_demo = st.sidebar.checkbox("Use the built-in sample data", value=False, key="demo")
    if use_demo:
        st.sidebar.info("Sample demo dataset active")
        return _build_demo_dataset()

    welcome()
    return None


def _has_col(name) -> bool:
    return name not in (None, "", "None")


def _totals(sub: pd.DataFrame, customer_col: str, sales_col: str, order_col: str) -> dict:
    spend = float(sub[sales_col].sum())
    orders = int(sub[order_col].nunique()) if _has_col(order_col) and order_col in sub else len(sub)
    return {"customers": int(sub[customer_col].nunique()), "spend": spend, "orders": orders,
            "aov": spend / orders if orders else 0.0}


def _change(now: float, before: float | None) -> float | None:
    return (now - before) / before * 100 if before else None


def _go(page: str) -> None:
    st.session_state["page"] = page


def _greeting() -> str:
    hour = datetime.now().hour
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"


def _trend_figure(monthly: pd.Series, currency: str) -> go.Figure:
    labels = [p.strftime("%b" if len(monthly) <= 12 else "%b '%y") for p in monthly.index]
    values = monthly.tolist()
    top = max(values) * 1.3 or 1
    fig = go.Figure(go.Scatter(
        x=labels, y=values, mode="lines+markers", fill="tozeroy", fillcolor="rgba(124,77,216,.13)",
        line=dict(color=VIOLET, width=3, shape="spline", smoothing=.8),
        marker=dict(size=9, color=VIOLET, line=dict(color="#fff", width=2)),
        hovertemplate="%{x}: " + currency + "%{y:,.0f}<extra></extra>"))
    fig.add_annotation(x=labels[-1], y=values[-1], text=f"<b>{money(values[-1], currency)}</b>", showarrow=False, yshift=26,
                       bgcolor="#efe7fd", bordercolor="#e0d3fb", borderpad=5, font=dict(color=VIOLET, size=12))
    ticks = [top * i / 4 for i in range(5)]
    fig.update_yaxes(tickvals=ticks, ticktext=[axis_label(t, currency) for t in ticks], range=[0, top], title=None)
    fig.update_xaxes(title=None, showgrid=False)
    fig = _style_dark_chart(fig)
    fig.update_layout(height=300, margin=dict(l=4, r=10, t=10, b=4), showlegend=False)
    return fig


def _donut_figure(counts: pd.Series) -> go.Figure:
    fig = go.Figure(go.Pie(
        labels=counts.index.tolist(), values=counts.tolist(), hole=.66, sort=False, textinfo="none",
        marker=dict(colors=[SEGMENT_COLORS.get(s, "#b9a2f2") for s in counts.index], line=dict(color="#fff", width=3)),
        hovertemplate="%{label}: %{value} customers<extra></extra>"))
    fig.add_annotation(text=f"<b>{int(counts.sum())}</b>", showarrow=False, font=dict(size=30, color=INK), y=.56)
    fig.add_annotation(text="Customers", showarrow=False, font=dict(size=12, color="#6f6a96"), y=.4)
    fig = _style_dark_chart(fig)
    fig.update_layout(height=230, margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    return fig


INSIGHT_ART = ('<svg class="insight-art" viewBox="0 0 160 120" aria-hidden="true">' + DEFS +
               '<g fill="url(#gA)"><rect x="40" y="78" width="22" height="34" rx="6" opacity=".6"/><rect x="70" y="58" width="22" height="54" rx="6" opacity=".8"/>'
               '<rect x="100" y="34" width="22" height="78" rx="6"/></g><polyline points="34,70 66,48 90,56 128,18" fill="none" stroke="#5b2fc0" '
               'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><polygon points="140,8 132,22 121,12" fill="#5b2fc0"/></svg>')


def _render_main_dashboard(
    filtered_df: pd.DataFrame,
    filtered_customers: pd.DataFrame,
    segment_summary: pd.DataFrame,
    spending_metrics: dict[str, float | int],
    customer_col: str,
    sales_col: str,
    order_col: str,
    date_col: str,
    has_valid_dates: bool,
    currency_symbol: str,
) -> None:
    """The home page: greeting, four KPI cards, trend, segments, top customers, insights and quick actions."""
    dated = bool(has_valid_dates and _has_col(date_col))
    data = filtered_df.dropna(subset=[date_col]) if dated else filtered_df
    periods = sorted(data[date_col].dt.to_period("M").unique(), reverse=True) if dated and not data.empty else []
    first = ((st.session_state.get("name") or st.session_state.get("username") or "there").split() or ["there"])[0]

    with st.container(key="hero"):
        st.markdown(f'<div class="hello-h">👋 {_greeting()}, {html.escape(first)}!</div>'
                    f'<div class="hello-p">Here’s what’s happening with your customers today.</div>', unsafe_allow_html=True)
        pill, _ = st.columns([1.1, 2.4])
        month = pill.selectbox("Report month", periods, key="dash_month", label_visibility="collapsed",
                               format_func=lambda p: f"📅  {p.strftime('%B %Y')}") if periods else None

    if month is not None:
        scoped = data[data[date_col] <= month.end_time]
        before = data[data[date_col] <= (month - 1).end_time]
        recent = [m for m in sorted(periods) if m <= month][-6:]
        history = [_totals(data[data[date_col] <= m.end_time], customer_col, sales_col, order_col) for m in recent]
    else:
        scoped, before, history = data, data.iloc[0:0], []
    now = _totals(scoped, customer_col, sales_col, order_col)
    old = _totals(before, customer_col, sales_col, order_col) if len(before) else None

    cards = [("people", "Total Customers", f"{now['customers']:,}", "customers", "#ece4fd", "#6d3fd0"),
             ("wallet", "Total Spend", money(now["spend"], currency_symbol), "spend", "#ece4fd", "#6d3fd0"),
             ("bag", "Total Orders", f"{now['orders']:,}", "orders", "#ece4fd", "#6d3fd0"),
             ("star", "Average Order Value", money(now["aov"], currency_symbol), "aov", "#fdf0e0", "#e9953c")]
    for col, (ico, label, value, key, tint, ink) in zip(st.columns(4), cards):
        col.markdown(kpi_card(ico, label, value, _change(now[key], old[key]) if old else None,
                              [h[key] for h in history], tint, ink), unsafe_allow_html=True)
    st.write("")

    trend_col, seg_col = st.columns([2.15, 1])
    with trend_col, st.container(key="card-trend"):
        head, ctl = st.columns([2.1, 1.2], vertical_alignment="center")
        head.markdown(card_head("chart", "Customer Spending Trends", "Monthly spending pattern and growth"), unsafe_allow_html=True)
        span = ctl.segmented_control("Range", ["6M", "1Y", "All"], default="6M", key="trend_range",
                                     label_visibility="collapsed") or "6M"
        if month is None:
            empty_state("No dates to chart", "Choose an order date column in the sidebar to see monthly spending.")
        else:
            monthly = scoped.groupby(scoped[date_col].dt.to_period("M"))[sales_col].sum()
            monthly = monthly.reindex(pd.period_range(monthly.index.min(), month, freq="M"), fill_value=0)
            monthly = monthly.tail({"6M": 6, "1Y": 12}.get(span, len(monthly)))
            st.plotly_chart(_trend_figure(monthly, currency_symbol), width="stretch", key="trend_chart",
                            config={"displayModeBar": False})

    counts = filtered_customers["Segment"].value_counts()
    with seg_col, st.container(key="card-seg"):
        st.markdown(card_head("people", "Customer Segments", "Grouped by spend, orders and recency"), unsafe_allow_html=True)
        st.plotly_chart(_donut_figure(counts), width="stretch", key="seg_donut", config={"displayModeBar": False})
        st.markdown("".join(
            f'<div class="leg"><i style="background:{SEGMENT_COLORS.get(s, "#b9a2f2")}"></i><b>{html.escape(str(s))}</b>'
            f'<span>{n / counts.sum():.0%}</span></div>' for s, n in counts.items()), unsafe_allow_html=True)

    top5 = filtered_customers.sort_values("Total_Spend", ascending=False).head(5)
    total_rev = float(filtered_customers["Total_Spend"].sum())
    top_share = float(top5["Total_Spend"].sum()) / total_rev * 100 if total_rev > 0 else 0.0

    c_top, c_ins, c_act = st.columns([1.2, 1.45, 1])
    with c_top, st.container(key="card-top"):
        st.markdown(card_head("trophy", "Top 5 Customers", "Highest spending customers"), unsafe_allow_html=True)
        biggest = float(top5["Total_Spend"].max()) or 1.0
        st.markdown("".join(
            f'<div class="top"><span class="n">{i}</span><div class="tb"><div class="tl">'
            f'<span class="nm">{html.escape(str(r[customer_col]))}</span><span class="amt">{currency_symbol}{r.Total_Spend:,.0f}</span></div>'
            f'<span class="bar"><i style="width:{r.Total_Spend / biggest * 100:.0f}%"></i></span></div></div>'
            for i, (_, r) in enumerate(top5.iterrows(), 1)), unsafe_allow_html=True)
        st.button("View all customers", key="link-viewall", type="tertiary", icon=":material/arrow_forward:",
                  on_click=_go, args=("Customer Overview",))

    lines = []
    change = _change(now["spend"], old["spend"]) if old else None
    lines.append(f"Customer spending {'increased' if change >= 0 else 'decreased'} by {abs(change):.0f}% compared to last month."
                 if change is not None else f"Customers have spent {money(now['spend'], currency_symbol)} so far.")
    if len(counts):
        lines.append(f"{counts.index[0]} make up {counts.iloc[0] / counts.sum():.0%} of your customer base.")
    lines.append(f"Top 5 customers contribute ~{top_share:.0f}% of total revenue.")
    with c_ins, st.container(key="card-insights"):
        st.markdown(card_head("bulb", "Key Insights") + "".join(
            f'<div class="insight">{icon("check")}<span>{html.escape(t)}</span></div>' for t in lines) + INSIGHT_ART,
            unsafe_allow_html=True)

    with c_act, st.container(key="card-actions"):
        st.markdown(card_head("bolt", "Quick Actions"), unsafe_allow_html=True)
        actions = [("View Reports", "assessment", "RFM & Reports"), ("Explore Segments", "groups", "Customer Segmentation"),
                   ("Predict Churn", "trending_down", "Churn Prediction"), ("Check Discounts", "sell", "Discount Analysis")]
        for label, ico, page in actions:
            st.button(label, key=f"qa-{ico}", icon=f":material/{ico}:", on_click=_go, args=(page,), width="stretch")

    with st.expander("More details: orders per customer and recent transactions"):
        fig = px.histogram(filtered_customers, x="Order_Count", nbins=min(20, max(5, int(filtered_customers["Order_Count"].nunique()))),
                           title="Orders per Customer", labels={"Order_Count": "Order Count"}, color_discrete_sequence=[VIOLET])
        st.plotly_chart(_style_dark_chart(fig), width="stretch")
        recent_rows = filtered_df.sort_values(date_col, ascending=False).head(10) if dated else filtered_df.tail(10)
        st.dataframe(recent_rows, width="stretch", hide_index=True)



def _render_segmentation_page(
    filtered_customers: pd.DataFrame,
    segment_summary: pd.DataFrame,
    rfm_df: pd.DataFrame,
    cluster_info: dict,
    customer_col: str,
    has_valid_dates: bool,
    currency_symbol: str,
) -> None:
    """Render K-Means customer segmentation charts, summary table, and exports."""
    banner("Customer Segmentation", "K-Means clustering with StandardScaler on customer spend, frequency, and recency")

    if cluster_info.get("note"):
        st.info(cluster_info["note"])

    features_label = ", ".join(f.replace("_", " ").lower() for f in cluster_info.get("features_used", []))
    st.caption(
        f"Your customers are sorted into {cluster_info.get('effective_k', 0)} groups, "
        f"based on: {features_label or 'no data'}."
    )

    # Top KPIs for the active segment filter
    total_seg_customers = len(filtered_customers)
    total_seg_spend = float(filtered_customers["Total_Spend"].sum())
    avg_seg_spend = total_seg_spend / total_seg_customers if total_seg_customers > 0 else 0.0
    avg_seg_orders = float(filtered_customers["Order_Count"].mean()) if total_seg_customers > 0 else 0.0

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Customers in View", f"{total_seg_customers:,}")
    k2.metric("Segment Revenue", format_currency(total_seg_spend, currency_symbol))
    k3.metric("Avg Spend / Customer", format_currency(avg_seg_spend, currency_symbol))
    k4.metric("Avg Orders / Customer", f"{avg_seg_orders:.2f}")

    st.markdown("---")

    section("Customer Map")
    howto("Every dot is one customer. The further right a dot is, the more orders that customer placed. The higher up, the more "
          "they spent. Dots with the same colour are in the same group. Hover over a dot to see who it is.")
    fig_map = px.scatter(
        filtered_customers, x="Order_Count", y="Total_Spend", color="Segment", color_discrete_map=SEGMENT_COLORS,
        hover_name=customer_col, labels={"Order_Count": "Number of orders", "Total_Spend": f"Total spent ({currency_symbol})"},
        title="Your customers: how often they buy vs how much they spend")
    fig_map.update_traces(marker=dict(size=13, line=dict(color="#fff", width=1.5)))
    st.plotly_chart(_style_dark_chart(fig_map), width="stretch")
    if st.toggle("Show the advanced 3D view", key="show_3d", help="Adds a third measure (days since last order). Drag to rotate."):
        third = "Recency_Days" if has_valid_dates and "Recency_Days" in filtered_customers else "Avg_Order_Value"
        fig_3d = px.scatter_3d(
            filtered_customers, x="Order_Count", y="Total_Spend", z=third, color="Segment",
            color_discrete_map=SEGMENT_COLORS, hover_name=customer_col,
        )
        fig_3d.update_layout(height=520)
        st.plotly_chart(_style_dark_chart(fig_3d), width="stretch")

    # Chart Row 1: Customer count & revenue/spend distribution by segment
    c_left, c_right = st.columns(2)
    with c_left:
        fig_count = px.bar(
            segment_summary,
            x="Segment",
            y="Customer_Count",
            color="Segment",
            color_discrete_map=SEGMENT_COLORS,
            text="Customer_Share_Pct",
            title="How many customers are in each group",
            labels={"Customer_Count": "Customers"},
        )
        fig_count.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        st.plotly_chart(_style_dark_chart(fig_count), width="stretch")

    with c_right:
        fig_rev = px.pie(
            segment_summary,
            names="Segment",
            values="Total_Spend",
            hole=0.45,
            color="Segment",
            color_discrete_map=SEGMENT_COLORS,
            title="Which group brings in the most money",
        )
        fig_rev.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(_style_dark_chart(fig_rev), width="stretch")

    if not segment_summary.empty:
        best = segment_summary.sort_values("Total_Spend").iloc[-1]
        plain(f"{best['Segment']} is your biggest earner: {best['Revenue_Share_Pct']:.0f}% of your sales come from "
              f"{best['Customer_Share_Pct']:.0f}% of your customers.")

    howto("Left: each bubble is a customer, and a bigger bubble means a bigger average bill. Use the two boxes to choose what "
          "the bottom and the side show. Right: compares what a customer spends in total with the size of one bill.")
    s_left, s_right = st.columns(2)
    with s_left:
        axis_options = ["Order_Count", "Total_Spend", "Avg_Order_Value"]
        if has_valid_dates and "Recency_Days" in filtered_customers.columns:
            axis_options.append("Recency_Days")

        ax1, ax2 = st.columns(2)
        x_axis = ax1.selectbox("Show along the bottom", axis_options, index=0,
                                 format_func=lambda c: c.replace("_", " "))
        y_axis = ax2.selectbox(
            "Show up the side",
            axis_options,
            index=1 if len(axis_options) > 1 else 0,
            format_func=lambda c: c.replace("_", " "),
        )

        hover_cols = [customer_col, "Total_Spend", "Order_Count", "Avg_Order_Value"]
        if has_valid_dates and "Recency_Days" in filtered_customers.columns:
            hover_cols.append("Recency_Days")

        fig_scatter = px.scatter(
            filtered_customers,
            x=x_axis,
            y=y_axis,
            size="Avg_Order_Value",
            color="Segment",
            color_discrete_map=SEGMENT_COLORS,
            hover_data=hover_cols,
            title=f"{y_axis.replace('_', ' ')} vs {x_axis.replace('_', ' ')}",
            size_max=34,
        )
        st.plotly_chart(_style_dark_chart(fig_scatter), width="stretch")

    with s_right:
        melted_avg = segment_summary.melt(
            id_vars="Segment",
            value_vars=["Avg_Spend_Per_Customer", "Avg_Order_Value"],
            var_name="Metric",
            value_name="Amount",
        )
        melted_avg["Metric"] = melted_avg["Metric"].replace(
            {
                "Avg_Spend_Per_Customer": "Avg Spend / Customer",
                "Avg_Order_Value": "Avg Order Value",
            }
        )
        fig_avg = px.bar(
            melted_avg,
            x="Segment",
            y="Amount",
            color="Metric",
            barmode="group",
            color_discrete_sequence=[VIOLET, "#6fcfc8"],
            title="Spend per customer vs size of one bill, by group",
            labels={"Amount": f"Amount ({currency_symbol})"},
        )
        st.plotly_chart(_style_dark_chart(fig_avg), width="stretch")

    st.markdown("---")
    section("Segment Summary Table")

    display_summary = segment_summary.copy()
    for money_col in ["Total_Spend", "Avg_Spend_Per_Customer", "Avg_Order_Value"]:
        display_summary[money_col] = display_summary[money_col].apply(
            lambda val: format_currency(val, currency_symbol)
        )
    display_summary["Customer_Share_Pct"] = display_summary["Customer_Share_Pct"].map(lambda v: f"{v:.1f}%")
    display_summary["Revenue_Share_Pct"] = display_summary["Revenue_Share_Pct"].map(lambda v: f"{v:.1f}%")
    display_summary["Avg_Order_Count"] = display_summary["Avg_Order_Count"].map(lambda v: f"{v:.2f}")
    if "Avg_Recency_Days" in display_summary.columns:
        display_summary["Avg_Recency_Days"] = display_summary["Avg_Recency_Days"].map(lambda v: f"{v:.1f} days")

    st.dataframe(display_summary, width="stretch", hide_index=True)

    section("Customer Segment Assignments")
    search_query = st.text_input("Search Customer ID", placeholder="Type a customer ID to filter")
    customer_table = filtered_customers.copy()
    if search_query.strip():
        customer_table = customer_table[
            customer_table[customer_col].str.contains(search_query.strip(), case=False, na=False)
        ]

    st.dataframe(customer_table, width="stretch", hide_index=True)

    merged_export = merge_segmentation_and_rfm(filtered_customers, rfm_df, customer_col)
    d1, d2 = st.columns(2)
    d1.download_button(
        label="Download Segmented & RFM CSV",
        data=merged_export.to_csv(index=False).encode("utf-8"),
        file_name="customer_segments_rfm.csv",
        mime="text/csv",
        width="stretch",
    )
    d2.download_button(
        label="Download Segment Summary CSV",
        data=segment_summary.to_csv(index=False).encode("utf-8"),
        file_name="segment_summary_report.csv",
        mime="text/csv",
        width="stretch",
    )


def _render_spending_page(
    filtered_df: pd.DataFrame,
    filtered_customers: pd.DataFrame,
    spending_metrics: dict[str, float | int],
    customer_col: str,
    sales_col: str,
    order_col: str,
    date_col: str,
    currency_symbol: str,
) -> None:
    """Render customer spending concentration and optional categorical breakdowns."""
    banner("Spending Analysis", "Evaluate customer spending concentration, order values, and category breakdowns")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Spend", format_currency(spending_metrics["total_spend"], currency_symbol))
    m2.metric(
        "Avg Spend / Customer",
        format_currency(spending_metrics["avg_spend_per_customer"], currency_symbol),
    )
    m3.metric(
        "Average Order Value",
        format_currency(spending_metrics["avg_order_value"], currency_symbol),
    )
    m4.metric(
        "Top 10% Revenue Share",
        f"{spending_metrics['top_10_pct_share']:.1f}%",
    )

    m5, m6, m7 = st.columns(3)
    m5.metric(
        "Median Spend / Customer",
        format_currency(spending_metrics["median_spend_per_customer"], currency_symbol),
    )
    m6.metric(
        "Top 10 Customers Share",
        f"{spending_metrics['top_10_customers_share']:.1f}%",
    )
    m7.metric(
        "Top 20% Revenue Share",
        f"{spending_metrics['top_20_pct_share']:.1f}%",
    )

    st.markdown("---")

    section("What-if Revenue Simulator")
    howto("Move the two sliders to see how much extra money you would earn if your best customers spent a little more. "
          "The purple bar is today. The green bar is the what-if.")
    s1, s2 = st.columns(2)
    share = s1.slider("Target the top customers (%)", 5, 100, 20, 5)
    lift = s2.slider("They spend more by (%)", 0, 50, 10)
    ranked = filtered_customers["Total_Spend"].sort_values(ascending=False)
    gain = float(ranked.head(max(1, round(len(ranked) * share / 100))).sum()) * lift / 100
    total = float(ranked.sum())
    fig_if = go.Figure(go.Bar(x=["Current", "Simulated"], y=[total, total + gain], marker_color=[VIOLET, "#6fcfc8"]))
    fig_if.update_layout(title=f"Extra revenue: {format_currency(gain, currency_symbol)}", height=320)
    st.plotly_chart(_style_dark_chart(fig_if), width="stretch")

    # Optional categorical breakdowns (Category, Gender, Region, etc.)
    section("Breakdown by Category / Demographic Column")
    excluded = [customer_col, sales_col]
    if order_col != "None":
        excluded.append(order_col)
    if date_col != "None":
        excluded.append(date_col)

    categorical_cols = detect_categorical_columns(filtered_df, exclude_cols=excluded)

    if categorical_cols:
        selected_dim = st.selectbox("Select Breakdown Column", categorical_cols, index=0)
        breakdown_df = compute_category_breakdown(
            filtered_df,
            group_col=selected_dim,
            sales_col=sales_col,
            customer_col=customer_col,
            order_col=order_col,
        )

        if not breakdown_df.empty:
            b_left, b_right = st.columns(2)
            with b_left:
                fig_dim_spend = px.bar(
                    breakdown_df,
                    x=selected_dim,
                    y="Total_Spend",
                    color="Total_Spend",
                    text="Revenue_Share_Pct",
                    title=f"Total Spend by {selected_dim}",
                    labels={"Total_Spend": f"Total Spend ({currency_symbol})"},
                    color_continuous_scale=PURPLES,
                )
                fig_dim_spend.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                st.plotly_chart(_style_dark_chart(fig_dim_spend), width="stretch")

            with b_right:
                fig_dim_avg = px.bar(
                    breakdown_df,
                    x=selected_dim,
                    y="Avg_Spend_Per_Customer",
                    color="Customer_Count",
                    title=f"Average Spend per Customer by {selected_dim}",
                    labels={"Avg_Spend_Per_Customer": f"Avg Spend ({currency_symbol})"},
                    color_continuous_scale=PURPLES,
                )
                st.plotly_chart(_style_dark_chart(fig_dim_avg), width="stretch")

            formatted_breakdown = breakdown_df.copy()
            for col in ["Total_Spend", "Avg_Spend_Per_Customer", "Avg_Order_Value"]:
                formatted_breakdown[col] = formatted_breakdown[col].apply(
                    lambda v: format_currency(v, currency_symbol)
                )
            formatted_breakdown["Revenue_Share_Pct"] = formatted_breakdown["Revenue_Share_Pct"].map(
                lambda v: f"{v:.1f}%"
            )
            st.dataframe(formatted_breakdown, width="stretch", hide_index=True)
    else:
        st.info(
            "No categorical columns (such as Category, Gender, or Region) with 2 to 25 "
            "unique values were detected for breakdown."
        )

    st.markdown("---")

    dist_left, dist_right = st.columns(2)
    with dist_left:
        section("Transaction Amount Distribution")
        howto("Each bar counts how many sales were about that size. The dashed line marks your typical (middle) bill.")
        fig_box = px.histogram(
            filtered_df, x=sales_col, nbins=20, title="How big are your bills?",
            labels={sales_col: f"Bill amount ({currency_symbol})"}, color_discrete_sequence=[VIOLET],
        )
        median_bill = float(filtered_df[sales_col].median())
        fig_box.add_vline(x=median_bill, line_dash="dash", line_color="#6fcfc8",
                          annotation_text=f"Typical bill {money(median_bill, currency_symbol)}")
        fig_box.update_yaxes(title="Number of sales")
        st.plotly_chart(_style_dark_chart(fig_box), width="stretch")

    with dist_right:
        section("Top 10 Spenders Concentration")
        top10 = filtered_customers.sort_values("Total_Spend", ascending=False).head(10).copy()
        total_rev = float(filtered_customers["Total_Spend"].sum())
        top10["Share_Pct"] = top10["Total_Spend"] / total_rev * 100.0 if total_rev > 0 else 0.0
        top10["Cumulative_Share_Pct"] = top10["Share_Pct"].cumsum()

        fig_pareto = px.bar(
            top10,
            x=customer_col,
            y="Share_Pct",
            color="Segment",
            color_discrete_map=SEGMENT_COLORS,
            title="How much of your sales each top customer brings",
            labels={"Share_Pct": "Revenue Share (%)"},
        )
        st.plotly_chart(_style_dark_chart(fig_pareto), width="stretch")
        if total_rev > 0:
            plain(f"Your top {len(top10)} customers bring {top10['Share_Pct'].sum():.0f}% of all your sales.")

    section("Descriptive Sales Statistics")
    stats_df = filtered_df[sales_col].describe().to_frame(name=sales_col)
    st.dataframe(stats_df, width="stretch")


def _render_rfm_page(
    filtered_customers: pd.DataFrame,
    segment_summary: pd.DataFrame,
    rfm_df: pd.DataFrame,
    rfm_has_dates: bool,
    rfm_message: str,
    spending_metrics: dict[str, float | int],
    customer_col: str,
    currency_symbol: str,
) -> None:
    """Render RFM analysis metrics, charts, table, and downloadable reports."""
    banner("RFM Analysis & Reports", "Recency, Frequency, and Monetary scoring (1-5) and exportable customer reports")

    if rfm_has_dates:
        st.success(rfm_message)
    else:
        st.warning(rfm_message)

    active_ids = set(filtered_customers[customer_col])
    filtered_rfm = rfm_df[rfm_df[customer_col].isin(active_ids)].copy()

    if filtered_rfm.empty:
        st.warning("No RFM records match the active segment filter.")
        return

    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Customers Scored", f"{len(filtered_rfm):,}")
    r2.metric(
        "Avg Recency",
        f"{filtered_rfm['Recency_Days'].mean():.1f} days" if rfm_has_dates else "N/A",
    )
    r3.metric("Avg Frequency", f"{filtered_rfm['Frequency'].mean():.2f}")
    r4.metric(
        "Avg Monetary",
        format_currency(filtered_rfm["Monetary"].mean(), currency_symbol),
    )

    st.markdown("---")

    rfm_seg_summary = (
        filtered_rfm.groupby("RFM_Segment", as_index=False)
        .agg(
            Customer_Count=(customer_col, "size"),
            Total_Monetary=("Monetary", "sum"),
            Avg_Monetary=("Monetary", "mean"),
            Avg_Frequency=("Frequency", "mean"),
        )
        .sort_values("Customer_Count", ascending=False)
    )

    howto("Left: how many customers fall in each RFM group (RFM scores recency, frequency and spend from 1 to 5). "
          "Right: each dot is a customer. Further right means they buy more often, and higher up means they spend more.")
    c_left, c_right = st.columns(2)
    with c_left:
        fig_rfm_bar = px.bar(
            rfm_seg_summary,
            x="RFM_Segment",
            y="Customer_Count",
            color="Avg_Monetary",
            title="How many customers in each RFM group",
            labels={"Customer_Count": "Customers", "Avg_Monetary": f"Avg Spend ({currency_symbol})"},
            color_continuous_scale=PURPLES,
        )
        st.plotly_chart(_style_dark_chart(fig_rfm_bar), width="stretch")

    with c_right:
        fig_fm = px.scatter(
            filtered_rfm,
            x="Frequency",
            y="Monetary",
            color="RFM_Segment",
            hover_data=[customer_col, "RFM_Score", "RFM_Total"],
            color_discrete_sequence=ACCENT_PALETTE,
            title="How often vs how much, by RFM group",
            labels={"Monetary": f"Total spent ({currency_symbol})", "Frequency": "Number of orders"},
        )
        st.plotly_chart(_style_dark_chart(fig_fm), width="stretch")

    if rfm_has_dates:
        section("Recency and Frequency Heatmap")
        howto("Going up means the customer bought more recently (5 is very recent). Going right means they buy more often "
              "(5 is very often). The number in each box is how many customers sit there. The top-right corner holds your best "
              "customers, and the bottom-left holds the ones you may be losing.")
        scores = [1, 2, 3, 4, 5]
        grid = pd.crosstab(filtered_rfm["R_Score"].astype(int), filtered_rfm["F_Score"].astype(int))
        grid = grid.reindex(index=scores, columns=scores, fill_value=0)
        fig_heat = px.imshow(
            grid, text_auto=True, origin="lower", color_continuous_scale=PURPLES,
            labels={"x": "Frequency score", "y": "Recency score", "color": "Customers"},
        )
        st.plotly_chart(_style_dark_chart(fig_heat), width="stretch")
        plain(f"{int(grid.loc[[4, 5], [4, 5]].values.sum())} customers are recent and frequent buyers (your best). "
              f"{int(grid.loc[[1, 2], [1, 2]].values.sum())} have not bought lately and rarely order (at risk of leaving).")

    section("RFM Customer Table")
    rfm_segments_available = sorted(filtered_rfm["RFM_Segment"].unique().tolist())
    selected_rfm_segments = st.multiselect(
        "Filter RFM Segments",
        options=rfm_segments_available,
        default=rfm_segments_available,
    )

    if not selected_rfm_segments:
        st.warning("Select at least one RFM segment to view customer rows.")
    else:
        rfm_view = filtered_rfm[filtered_rfm["RFM_Segment"].isin(selected_rfm_segments)]
        st.dataframe(rfm_view, width="stretch", hide_index=True)

    st.markdown("---")
    section("Download Reports")

    merged_report = merge_segmentation_and_rfm(filtered_customers, filtered_rfm, customer_col)
    summary_text = build_summary_report_text(
        spending_metrics=spending_metrics,
        segment_summary=segment_summary,
        rfm_df=filtered_rfm,
        has_valid_dates=rfm_has_dates,
        currency_symbol=currency_symbol,
    )

    b1, b2, b3 = st.columns(3)
    b1.download_button(
        label="Download Segmented & RFM CSV",
        data=merged_report.to_csv(index=False).encode("utf-8"),
        file_name="customer_segmented_rfm_report.csv",
        mime="text/csv",
        width="stretch",
    )
    b2.download_button(
        label="Download Segment Summary CSV",
        data=segment_summary.to_csv(index=False).encode("utf-8"),
        file_name="segment_summary_report.csv",
        mime="text/csv",
        width="stretch",
    )
    b3.download_button(
        label="Download Executive Summary TXT",
        data=summary_text.encode("utf-8"),
        file_name="customer_analytics_summary.txt",
        mime="text/plain",
        width="stretch",
    )


def _render_customer_overview_page(
    filtered_customers: pd.DataFrame,
    customer_col: str,
    currency_symbol: str,
) -> None:
    """Render searchable customer summary metrics and table."""
    banner("Customer Overview", "Inspect individual customer spending, order counts, and cluster labels")

    c1, c2, c3 = st.columns(3)
    c1.metric("Unique Customers", f"{len(filtered_customers):,}")
    c2.metric(
        "Total Customer Spend",
        format_currency(filtered_customers["Total_Spend"].sum(), currency_symbol),
    )
    c3.metric(
        "Average Spend / Customer",
        format_currency(filtered_customers["Total_Spend"].mean(), currency_symbol),
    )

    search_id = st.text_input("Filter by Customer ID", placeholder="Enter Customer ID")
    view_df = filtered_customers.copy()
    if search_id.strip():
        view_df = view_df[view_df[customer_col].str.contains(search_id.strip(), case=False, na=False)]

    if not view_df.empty:
        section("Customer Spotlight")
        who = st.selectbox("Choose a customer", view_df[customer_col].tolist())
        axes = [c for c in ["Total_Spend", "Order_Count", "Avg_Order_Value"] if c in view_df]
        row = filtered_customers[filtered_customers[customer_col] == who].iloc[0]
        ranks = [float((filtered_customers[c] <= row[c]).mean() * 100) for c in axes]
        names = [c.replace("_", " ") for c in axes]
        howto("Each bar shows how many of your customers this person beats. 80% means they spend or order more than 80 out of "
              "every 100 customers.")
        fig_rank = go.Figure(go.Bar(x=ranks, y=names, orientation="h", marker_color=VIOLET,
                                    text=[f"{r:.0f}%" for r in ranks], textposition="outside"))
        fig_rank.update_xaxes(range=[0, 115], title="Share of customers they beat (%)")
        fig_rank.update_layout(title=f"How {who} compares with your other customers", height=300)
        st.plotly_chart(_style_dark_chart(fig_rank), width="stretch")

    section("Customer Details")
    st.dataframe(view_df, width="stretch", hide_index=True)


def _render_dataset_page(cleaned_df: pd.DataFrame, clean_status: dict) -> None:
    """Render dataset schema diagnostics, quality stats, and cleaned CSV download."""
    banner("Dataset Information", "Inspect cleaned records, missing values, and export data")

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Valid Rows", f"{len(cleaned_df):,}")
    d2.metric("Total Columns", f"{len(cleaned_df.columns):,}")
    d3.metric("Dropped Invalid Rows", f"{int(clean_status['dropped_rows']):,}")
    d4.metric("Duplicate Rows", f"{int(cleaned_df.duplicated().sum()):,}")

    section("Dataset Preview")
    st.dataframe(cleaned_df.head(25), width="stretch", hide_index=True)

    section("Column Information")
    info_df = pd.DataFrame(
        {
            "Column": cleaned_df.columns,
            "Data Type": cleaned_df.dtypes.astype(str).values,
            "Missing Values": cleaned_df.isnull().sum().values,
        }
    )
    st.dataframe(info_df, width="stretch", hide_index=True)

    section("Explore a Column")
    column = st.selectbox("Column", cleaned_df.columns.tolist())
    counts = cleaned_df[column].astype(str).value_counts().head(15).rename_axis(column).reset_index(name="Rows")
    fig_col = px.bar(counts, x=column, y="Rows", color="Rows", color_continuous_scale=PURPLES,
                     title=f"Most common values in {column}")
    st.plotly_chart(_style_dark_chart(fig_col), width="stretch")

    section("Download Cleaned Dataset")
    csv_bytes = cleaned_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Cleaned CSV",
        data=csv_bytes,
        file_name="customer_data_cleaned.csv",
        mime="text/csv",
    )


KEEP_PREFIXES = ("customer_col_", "sales_col_", "date_col_", "order_col_")
KEEP_KEYS = ("data_source", "currency", "n_groups", "demo")


def _keep_sidebar_choices() -> None:
    """Streamlit forgets a widget's value on any page that does not draw it (Shop Manager and Discount Analysis
    do not draw the data controls). Re-saving the values on every run keeps them, so nothing resets."""
    for key in list(st.session_state):
        if key in KEEP_KEYS or key.startswith(KEEP_PREFIXES):
            st.session_state[key] = st.session_state[key]


def render_dashboard() -> None:
    """Main authenticated entry point for the Customer Analytics dashboard."""
    inject_theme()
    _keep_sidebar_choices()

    if st.session_state.get("role") != "keeper":
        st.error("This area is for shop keepers.")
        st.stop()

    sidebar_header(str(st.session_state.get("name") or st.session_state.get("username") or "User"), "Shop keeper")
    toast_new_orders()
    waiting = shop.new_order_count()
    icons = {"Dashboard": "dashboard", "Shop Manager": "storefront", "Customer Segmentation": "groups",
             "Spending Analysis": "monitoring", "RFM & Reports": "description", "Customer Overview": "person",
             "Customer Insights": "lightbulb", "Churn Prediction": "trending_down", "Discount Analysis": "sell",
             "Dataset Info": "table_chart"}
    page = st.sidebar.radio("Navigation", list(icons), key="page", label_visibility="collapsed",
                            format_func=lambda p: f":material/{icons[p]}: {p}"
                            + (f"  🔴 {waiting}" if p == "Shop Manager" and waiting else ""))

    if page == "Dashboard":
        order_alert(lambda: _go("Shop Manager"))
    if page == "Shop Manager":
        render_shop_manager()
    elif page == "Discount Analysis":
        render_discount_analysis(_style_dark_chart)
    else:
        _render_page(page)

    st.sidebar.divider()
    if st.sidebar.button("Logout", icon=":material/logout:", width="stretch", key="logout"):
        st.session_state.update(logged_in=False, username="", role="", name="", csv=None, page="Dashboard")
        st.rerun()
    sidebar_footer()


def _render_page(page: str) -> None:
    """Load the data and draw the selected section."""
    raw_df = _load_source_dataframe()
    if raw_df is None:
        return
    if raw_df.empty:
        st.error("The dataset is empty.")
        return

    controls = column_controls(raw_df)
    if controls is None:
        return
    customer_col = str(controls["customer_col"])
    sales_col = str(controls["sales_col"])
    order_col = str(controls["order_col"])
    date_col = str(controls["date_col"])
    currency_symbol = str(controls["currency_symbol"])
    n_clusters = int(controls["n_clusters"])

    if customer_col == sales_col:
        st.warning("Customer ID and Sales Amount are mapped to the same column. Check your sidebar mapping.")

    cleaned_df, clean_status = clean_sales_dataframe(
        raw_df,
        customer_col=customer_col,
        sales_col=sales_col,
        order_col=order_col,
        date_col=date_col,
    )

    if cleaned_df.empty:
        st.error(
            "No valid customer and numeric sales records were found after cleaning. "
            "Please verify the Customer ID and Sales Amount column mapping."
        )
        return

    if clean_status["date_col_selected"] and not clean_status["has_valid_dates"]:
        st.sidebar.warning("Selected Order Date column contains no parseable dates.")

    # Build customer features and run K-Means segmentation
    customer_features, has_valid_dates = build_customer_features(
        cleaned_df,
        customer_col=customer_col,
        sales_col=sales_col,
        order_col=order_col,
        date_col=date_col,
    )

    segmented_customers, cluster_info = segment_customers_kmeans(
        customer_features,
        n_clusters=n_clusters,
        has_valid_dates=has_valid_dates,
    )

    available_segments = (
        segmented_customers.groupby("Segment")["Total_Spend"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    selected_segments = st.sidebar.multiselect(
        "Show these customer groups",
        options=available_segments,
        default=available_segments,
    )

    if not selected_segments:
        st.warning("No customer segments selected. Choose at least one segment in the sidebar filter.")
        return

    filtered_customers = segmented_customers[
        segmented_customers["Segment"].isin(selected_segments)
    ].copy()

    if filtered_customers.empty:
        st.warning("No customers match the current segment filter.")
        return

    active_customer_ids = set(filtered_customers[customer_col])
    filtered_df = cleaned_df[cleaned_df[customer_col].isin(active_customer_ids)].copy()

    if len(selected_segments) < len(available_segments):
        st.sidebar.caption(
            f"Showing {len(filtered_customers):,} of {len(segmented_customers):,} customers"
        )

    spending_metrics = compute_spending_metrics(
        filtered_df,
        customer_col=customer_col,
        sales_col=sales_col,
        order_col=order_col,
    )
    segment_summary = summarize_segments(filtered_customers, has_valid_dates=has_valid_dates)
    rfm_df, rfm_has_dates, rfm_message = compute_rfm_analysis(
        cleaned_df,
        customer_col=customer_col,
        sales_col=sales_col,
        order_col=order_col,
        date_col=date_col,
    )

    # Route to selected page
    if page == "Dashboard":
        _render_main_dashboard(
            filtered_df=filtered_df,
            filtered_customers=filtered_customers,
            segment_summary=segment_summary,
            spending_metrics=spending_metrics,
            customer_col=customer_col,
            sales_col=sales_col,
            order_col=order_col,
            date_col=date_col,
            has_valid_dates=has_valid_dates,
            currency_symbol=currency_symbol,
        )
    elif page == "Customer Segmentation":
        _render_segmentation_page(
            filtered_customers=filtered_customers,
            segment_summary=segment_summary,
            rfm_df=rfm_df,
            cluster_info=cluster_info,
            customer_col=customer_col,
            has_valid_dates=has_valid_dates,
            currency_symbol=currency_symbol,
        )
    elif page == "Spending Analysis":
        _render_spending_page(
            filtered_df=filtered_df,
            filtered_customers=filtered_customers,
            spending_metrics=spending_metrics,
            customer_col=customer_col,
            sales_col=sales_col,
            order_col=order_col,
            date_col=date_col,
            currency_symbol=currency_symbol,
        )
    elif page == "RFM & Reports":
        _render_rfm_page(
            filtered_customers=filtered_customers,
            segment_summary=segment_summary,
            rfm_df=rfm_df,
            rfm_has_dates=rfm_has_dates,
            rfm_message=rfm_message,
            spending_metrics=spending_metrics,
            customer_col=customer_col,
            currency_symbol=currency_symbol,
        )
    elif page == "Customer Overview":
        _render_customer_overview_page(
            filtered_customers=filtered_customers,
            customer_col=customer_col,
            currency_symbol=currency_symbol,
        )
    elif page == "Customer Insights":
        render_insights(filtered_customers, customer_col, currency_symbol, _style_dark_chart)
    elif page == "Churn Prediction":
        render_churn(filtered_df, customer_col, sales_col, date_col, order_col, currency_symbol, _style_dark_chart)
    elif page == "Dataset Info":
        _render_dataset_page(cleaned_df=cleaned_df, clean_status=clean_status)

    st.markdown("---")
    st.caption(
        "Customer Segmentation & Analytics · Python, Streamlit, scikit-learn and Plotly"
    )