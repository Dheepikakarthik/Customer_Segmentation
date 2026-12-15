"""Targeted marketing recommendations. Run: streamlit run recommendations.py"""
import pandas as pd
import plotly.express as px
import streamlit as st

# segment: (priority, offer, channel, timing, message)
PLAYBOOK = {
    "Win back": (1, "Comeback discount", "Phone / WhatsApp", "This week", "We miss you! Here is a comeback offer just for you."),
    "One-time buyer": (2, "Welcome-back coupon", "SMS / Email", "Within 2 weeks", "Thanks for your first order. Enjoy a coupon on your next one."),
    "VIP": (3, "Early access and perks", "Personal message", "Monthly", "As a valued customer, you get early access to our new range."),
    "Loyal": (4, "Bundles and referral reward", "App / Email", "Every 2 weeks", "Save on bundles, and earn a reward when you refer a friend."),
    "Big spender per order": (5, "Next-visit voucher", "Email", "Within 30 days", "Here is a voucher for your next visit."),
    "Inactive low value": (6, "Seasonal sale alert", "Bulk email", "Next campaign", "Our seasonal sale is on. Come take a look."),
    "Regular": (7, "Recommended products", "Email newsletter", "Monthly", "Picked for you: products you may like."),
}


def recommend(sales: pd.DataFrame, customer: str, amount: str, date: str | None = None) -> pd.DataFrame:
    """Turn transaction rows into one recommendation per customer."""
    data = sales.dropna(subset=[customer]).copy()
    data[amount] = pd.to_numeric(data[amount], errors="coerce")
    data = data.dropna(subset=[amount])
    result = data.groupby(customer)[amount].agg(Total_Spend="sum", Orders="count", Avg_Order="mean")

    result["Days_Inactive"] = float("nan")
    if date:
        data[date] = pd.to_datetime(data[date], errors="coerce", format="mixed", dayfirst=True)
        last = data.groupby(customer)[date].max()
        result["Days_Inactive"] = (data[date].max() - last).dt.days

    spend = result["Total_Spend"].rank(pct=True)
    orders = result["Orders"].rank(pct=True)
    basket = result["Avg_Order"].rank(pct=True)
    cutoff = result["Days_Inactive"].quantile(0.75)

    def segment(key):
        if result.at[key, "Days_Inactive"] > cutoff:
            return "Win back" if spend[key] >= 0.5 else "Inactive low value"
        if spend[key] >= 0.75 and orders[key] >= 0.5:
            return "VIP"
        if result.at[key, "Orders"] == 1:
            return "One-time buyer"
        if orders[key] >= 0.75:
            return "Loyal"
        if basket[key] >= 0.75:
            return "Big spender per order"
        return "Regular"

    result["Segment"] = [segment(key) for key in result.index]
    for i, column in enumerate(["Priority", "Offer", "Channel", "Timing", "Message"]):
        result[column] = result["Segment"].map(lambda s: PLAYBOOK[s][i])
    return result.reset_index().sort_values(["Priority", "Total_Spend"], ascending=[True, False])


def main() -> None:
    st.set_page_config(page_title="Marketing Recommendations", layout="wide")
    st.title("Targeted Marketing Recommendations")
    file = st.file_uploader("Upload sales CSV", type="csv")
    if not file:
        st.info("Upload a CSV with a customer ID and a sales amount. An order date is optional.")
        return

    sales = pd.read_csv(file)
    columns = list(sales.columns)
    c1, c2, c3 = st.columns(3)
    customer = c1.selectbox("Customer column", columns, index=None)
    amount = c2.selectbox("Amount column", columns, index=None)
    date = c3.selectbox("Order date column (optional)", columns, index=None)
    if not customer or not amount or customer == amount:
        st.info("Choose two different columns for customer and amount.")
        return

    result = recommend(sales, customer, amount, date)
    if result.empty:
        st.warning("No usable rows. Check the selected columns.")
        return

    chosen = st.multiselect("Segments", sorted(result["Segment"].unique()), placeholder="All segments")
    view = result[result["Segment"].isin(chosen)] if chosen else result

    counts = view["Segment"].value_counts().rename_axis("Segment").reset_index(name="Customers")
    st.plotly_chart(px.bar(counts, x="Segment", y="Customers", color="Segment"), width="stretch")

    who = st.selectbox("Customer", view[customer].tolist())
    row = view[view[customer] == who].iloc[0]
    st.success(f"**{row['Segment']}**: {row['Offer']} via {row['Channel']} ({row['Timing']})")
    st.code(row["Message"], language=None)

    st.dataframe(view, width="stretch", hide_index=True)
    st.download_button("Download campaign list", view.to_csv(index=False).encode("utf-8-sig"),
                       "campaign_list.csv", "text/csv")


if __name__ == "__main__":
    main()