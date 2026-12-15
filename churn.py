"""Customer churn prediction: learn from past behaviour who is likely to stop buying."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from views import banner, howto, plain


def features(data: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    g = data.groupby("customer")
    f = g.agg(first=("date", "min"), last=("date", "max"), orders=("order", "nunique"),
              spend=("amount", "sum"))
    f["days_since_order"] = (as_of - f.pop("last")).dt.days
    f["days_as_customer"] = (as_of - f.pop("first")).dt.days
    f["average_order"] = f["spend"] / f["orders"]
    return f


def rule_scores(data: pd.DataFrame, window: int) -> pd.DataFrame:
    """For small datasets: compare each customer's silence with their usual buying gap."""
    now = features(data, data["date"].max())
    visits = data.assign(day=data["date"].dt.normalize()).groupby("customer")["day"].nunique()
    gap = ((now["days_as_customer"] - now["days_since_order"]) / (visits - 1)).where(visits > 1)
    typical = gap.median()
    gap = gap.fillna(typical if pd.notna(typical) else window / 2).clip(lower=1)
    now["churn_probability"] = (now["days_since_order"] / (2 * gap) * 100).clip(upper=100)
    # anyone silent for the whole churn period counts as lost
    now.loc[now["days_since_order"] >= window, "churn_probability"] = 100
    return now


def predict_churn(data: pd.DataFrame, window: int):
    """data needs columns customer, date, amount, order. Returns (scores, auc); auc is None for rule scores."""
    end = data["date"].max()
    cutoff = end - pd.Timedelta(days=window)
    past = data[data["date"] <= cutoff]
    if past.empty:
        return rule_scores(data, window), None
    x = features(past, cutoff)
    bought_again = set(data.loc[data["date"] > cutoff, "customer"])
    y = (~x.index.isin(bought_again)).astype(int)
    if len(x) < 30 or min(y.sum(), len(y) - y.sum()) < 5:
        return rule_scores(data, window), None
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    folds = StratifiedKFold(5, shuffle=True, random_state=42)
    auc = roc_auc_score(y, cross_val_predict(model, x, y, cv=folds, method="predict_proba")[:, 1])
    model.fit(x, y)
    now = features(data, end)
    now["churn_probability"] = model.predict_proba(now[x.columns])[:, 1] * 100
    return now, auc


def render_churn(sales, customer_col, sales_col, date_col, order_col, currency, style) -> None:
    banner("Churn Prediction", "Which customers are likely to stop buying")
    if not date_col or date_col == "None":
        st.info("Churn prediction needs an order date column. Select one in the sidebar.")
        return
    data = pd.DataFrame({
        "customer": sales[customer_col],
        "date": pd.to_datetime(sales[date_col], errors="coerce"),
        "amount": pd.to_numeric(sales[sales_col], errors="coerce"),
    })
    has_order = order_col and order_col != "None"
    data["order"] = sales[order_col] if has_order else data["date"].dt.date
    data = data.dropna()

    c1, c2 = st.columns(2)
    window = c1.slider("Churned means no purchase for (days)", 30, 365, 90, 15)
    threshold = c2.slider("High risk from (%)", 10, 90, 60, 5)
    if data.empty:
        st.warning("No usable rows. Check the date and amount columns in the sidebar.")
        return
    scores, auc = predict_churn(data, window)
    label = "Churn probability" if auc is not None else "Churn risk score"
    if auc is None:
        st.info("There isn't enough history to train a prediction model, so this page shows a simple risk score: "
                "how long each customer has been silent compared with their usual buying gap. It is not a probability.")

    scores["risk"] = scores["churn_probability"].map(lambda p: "High" if p >= threshold else "Low")
    high = scores[scores["risk"] == "High"]
    m1, m2, m3 = st.columns(3)
    m1.metric("High-risk customers", f"{len(high):,}", f"{len(high) / len(scores):.0%} of all", delta_color="off")
    m2.metric("Past spend at risk", f"{currency}{high['spend'].sum():,.0f}")
    if auc is None:
        m3.metric("Method", "Simple rule")
    else:
        m3.metric("Model score (AUC)", f"{auc:.2f}", help="0.5 is guessing, 1.0 is perfect. Below 0.65 is weak.")

    if len(high):
        plain(f"{len(high):,} customers look likely to stop buying. Between them they have spent {currency}{high['spend'].sum():,.0f}. "
              "Contact them first.")
    else:
        plain("No customers look likely to stop buying right now.")
    howto("Left: how many customers sit at each risk level. The further right, the more likely they are to stop buying. "
          "Right: each dot is a customer. Dots further right have been silent longer, and dots higher up have spent more, "
          "so the top-right dots are the ones to contact first.")
    colors = {"High": "#F08F8F", "Low": "#6FCFC8"}
    left, right = st.columns(2)
    left.plotly_chart(style(px.histogram(scores, x="churn_probability", color="risk", nbins=20,
                      color_discrete_map=colors, title=label)), width="stretch")
    right.plotly_chart(style(px.scatter(scores.reset_index(), x="days_since_order", y="spend", color="risk",
                       hover_name="customer", color_discrete_map=colors, title="Who to contact first",
                       labels={"days_since_order": "Days since last order", "spend": f"Total spent ({currency})"})), width="stretch")

    who = st.selectbox("Check one customer", scores.sort_values("churn_probability", ascending=False).index.tolist())
    gauge = go.Figure(go.Indicator(mode="gauge+number", value=scores.at[who, "churn_probability"], title={"text": label},
                      number={"suffix": "%"}, gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#7C4DD8"}}))
    gauge.update_layout(height=260)
    st.plotly_chart(style(gauge), width="stretch")

    table = high.sort_values("spend", ascending=False).reset_index()
    st.dataframe(table, width="stretch", hide_index=True)
    st.download_button("Download high-risk list", table.to_csv(index=False).encode("utf-8-sig"),
                       "churn_risk.csv", "text/csv")