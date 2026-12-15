"""Customer-wise business insights and targeted marketing recommendations."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from views import banner, howto, plain, section

# persona: (action, offer, channel, timing)
PLAYBOOK = {
    "Win back": ("Re-engage before they are lost", "Personal comeback discount", "Phone / WhatsApp", "This week"),
    "VIP": ("Protect and reward", "Early access and loyalty perks", "Personal message", "Monthly"),
    "Loyal": ("Grow the basket", "Bundles and referral reward", "App / Email", "Every 2 weeks"),
    "Big spender per order": ("Bring them back more often", "Voucher for the next visit", "Email", "Within 30 days"),
    "One-time buyer": ("Win the second order", "Welcome-back coupon", "SMS / Email", "Within 2 weeks"),
    "Inactive low value": ("Low-cost reactivation", "Seasonal sale alert", "Bulk email", "Next campaign"),
    "Regular": ("Nurture", "Recommended products", "Email newsletter", "Monthly"),
}


def build_insights(customers: pd.DataFrame) -> pd.DataFrame:
    df = customers.copy()
    df["Spend_Pct"] = df["Total_Spend"].rank(pct=True) * 100
    df["Order_Pct"] = df["Order_Count"].rank(pct=True) * 100
    df["AOV_Pct"] = df["Avg_Order_Value"].rank(pct=True) * 100
    if "Recency_Days" in df:
        lapsed = df["Recency_Days"] > df["Recency_Days"].quantile(0.75)
    else:
        lapsed = pd.Series(False, index=df.index)

    def persona(r):
        if lapsed[r.name]:
            return "Win back" if r.Spend_Pct >= 50 else "Inactive low value"
        if r.Spend_Pct >= 75 and r.Order_Pct >= 50:
            return "VIP"
        if r.Order_Count <= 1:
            return "One-time buyer"
        if r.Order_Pct >= 75:
            return "Loyal"
        if r.AOV_Pct >= 75:
            return "Big spender per order"
        return "Regular"

    df["Persona"] = df.apply(persona, axis=1)
    for i, name in enumerate(["Action", "Offer", "Channel", "Timing"]):
        df[name] = df["Persona"].map(lambda p: PLAYBOOK[p][i])
    return df


def business_recommendations(df: pd.DataFrame, currency: str) -> None:
    """Store-wide advice worked out from all customers in view."""
    section("Business Recommendations")
    total = df["Total_Spend"].sum()
    if total <= 0:
        st.info("Recommendations need a positive sales total.")
        return
    top = df["Total_Spend"].nlargest(max(1, round(len(df) * 0.2))).sum() / total
    once = (df["Order_Count"] <= 1).mean()
    risk = df[df["Persona"] == "Win back"]
    st.info(f"**Protect your best customers.** The top 20% bring in {top:.0%} of revenue. "
            "Give them loyalty perks and personal follow-up.")
    if once > 0:
        st.warning(f"**Improve repeat purchases.** {once:.0%} of customers have ordered only once. "
                   "Send a second-order coupon within two weeks.")
    if len(risk):
        st.error(f"**Win back lapsing customers.** {len(risk):,} of them have spent "
                 f"{currency}{risk['Total_Spend'].sum():,.0f}. Contact them this week.")
    st.success(f"**Raise basket size.** The average order is about {currency}{total / df['Order_Count'].sum():,.0f}. "
               "Try bundles or free delivery just above that amount.")


def render_insights(customers: pd.DataFrame, customer_col: str, currency: str, style) -> None:
    banner("Customer Insights", "Customer-wise insights and targeted marketing recommendations")
    if customers.empty:
        st.info("No customers match the current filters.")
        return
    df = build_insights(customers)
    business_recommendations(df, currency)

    section("Customer Recommendations")

    chosen = st.multiselect("Personas", sorted(df["Persona"].unique()), placeholder="All personas")
    view = df[df["Persona"].isin(chosen)] if chosen else df
    rate = st.slider("Assumed campaign response rate (%)", 1, 50, 10)

    c1, c2, c3 = st.columns(3)
    c1.metric("Customers targeted", f"{len(view):,}")
    c2.metric("Their total spend", f"{currency}{view['Total_Spend'].sum():,.0f}")
    c3.metric("Estimated campaign revenue", f"{currency}{view['Avg_Order_Value'].sum() * rate / 100:,.0f}",
              help="One average order from each customer who responds. An assumption, not a forecast.")

    howto("Left: each box is a customer type, and a bigger box means that type brings in more money. Click a box to zoom in. "
          "Right: each dot is a customer. Further right means more orders, and higher up means more spending.")
    left, right = st.columns(2)
    with left:
        fig = px.treemap(view, path=["Persona", customer_col], values=view["Total_Spend"].clip(lower=0),
                         title="Where your money comes from (click a box to zoom)")
        st.plotly_chart(style(fig), width="stretch")
    with right:
        fig = px.scatter(view, x="Order_Count", y="Total_Spend", color="Persona", size=view["AOV_Pct"],
                         hover_name=customer_col, title="How often vs how much, by customer type",
                         labels={"Order_Count": "Number of orders", "Total_Spend": f"Total spent ({currency})"})
        st.plotly_chart(style(fig), width="stretch")

    section("Customer Insight Card")
    who = st.selectbox("Search or choose a customer", view[customer_col].tolist(), key="insight_customer")
    row = view[view[customer_col] == who].iloc[0]
    info, gauge = st.columns([2, 1])
    with info:
        st.markdown(f"#### {row['Persona']}: {row['Action']}")
        recency = f" Last order {row['Recency_Days']:.0f} days ago." if "Recency_Days" in row else ""
        st.write(f"Spent {currency}{row['Total_Spend']:,.0f} over {row['Order_Count']:.0f} order(s), averaging "
                 f"{currency}{row['Avg_Order_Value']:,.0f}. Spends at least as much as "
                 f"{row['Spend_Pct']:.0f}% of customers.{recency}")
        st.success(f"**Offer:** {row['Offer']}  \n**Channel:** {row['Channel']}  \n**When:** {row['Timing']}")
    with gauge:
        fig = go.Figure(go.Indicator(mode="gauge+number", value=row["Spend_Pct"], title={"text": "Value rank (100 = best customer)"},
                                     gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#7C4DD8"}}))
        fig.update_layout(height=260)
        st.plotly_chart(style(fig), width="stretch")

    section("Campaign List")
    table = view.sort_values("Total_Spend", ascending=False)[
        [customer_col, "Persona", "Total_Spend", "Order_Count", "Action", "Offer", "Channel", "Timing"]]
    st.dataframe(table, width="stretch", hide_index=True)
    st.download_button("Download campaign list (CSV)", table.to_csv(index=False).encode("utf-8-sig"),
                       "campaign_list.csv", "text/csv")