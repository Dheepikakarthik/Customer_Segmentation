"""Analytical helpers for customer segmentation, spending analysis, and RFM scoring."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


SEGMENT_LABEL_MAP: dict[int, list[str]] = {
    2: [
        "Champions / High-Value",
        "At-Risk / Low Engagement",
    ],
    3: [
        "Champions / High-Value",
        "Potential / Mid-Tier",
        "At-Risk / Low Engagement",
    ],
    4: [
        "Champions / High-Value",
        "Loyal Customers",
        "Potential / Mid-Tier",
        "At-Risk / Low Engagement",
    ],
    5: [
        "Champions / High-Value",
        "Loyal Customers",
        "Potential / Mid-Tier",
        "Need Attention",
        "At-Risk / Low Engagement",
    ],
    6: [
        "Champions / High-Value",
        "Loyal Customers",
        "Potential / Mid-Tier",
        "Promising",
        "Need Attention",
        "At-Risk / Low Engagement",
    ],
}

SEGMENT_COLORS: dict[str, str] = {
    "Champions / High-Value": "#7C4DD8",
    "Loyal Customers": "#B9A2F2",
    "Potential / Mid-Tier": "#8FB7F0",
    "Promising": "#D6A8F0",
    "Need Attention": "#F8C98E",
    "At-Risk / Low Engagement": "#6FCFC8",
    "Single Segment (Identical Metrics)": "#9D84EA",
}

PRIORITY_CATEGORY_KEYWORDS = (
    "category",
    "subcategory",
    "gender",
    "segment",
    "region",
    "state",
    "city",
    "payment",
    "channel",
    "product",
)


def format_currency(value: float | int | None, symbol: str = "₹") -> str:
    """Format a numeric amount cleanly with the configured currency symbol."""
    if value is None or pd.isna(value):
        return f"{symbol}0.00"
    numeric = float(value)
    if numeric < 0:
        return f"-{symbol}{abs(numeric):,.2f}"
    return f"{symbol}{numeric:,.2f}"


def detect_column(columns: list[str], candidates: list[str]) -> str | None:
    """Return the first matching column name ignoring case, spaces, and punctuation."""
    normalized = {
        "".join(ch.lower() for ch in col if ch.isalnum()): col
        for col in columns
    }
    for candidate in candidates:
        key = "".join(ch.lower() for ch in candidate if ch.isalnum())
        if key in normalized:
            return normalized[key]
    return None


def detect_categorical_columns(
    df: pd.DataFrame,
    exclude_cols: list[str] | None = None,
    max_unique: int = 25,
) -> list[str]:
    """Identify low-to-medium cardinality columns suitable for spending breakdowns."""
    excluded = set(exclude_cols or [])
    candidates: list[str] = []

    for col in df.columns:
        if col in excluded:
            continue
        nunique = df[col].nunique(dropna=True)
        if nunique < 2 or nunique > max_unique:
            continue
        is_categorical = (
            pd.api.types.is_string_dtype(df[col])
            or pd.api.types.is_object_dtype(df[col])
            or isinstance(df[col].dtype, pd.CategoricalDtype)
            or pd.api.types.is_bool_dtype(df[col])
        )
        # Allow low-cardinality integer codes only if named like a business dimension
        if is_categorical or any(kw in col.lower() for kw in PRIORITY_CATEGORY_KEYWORDS):
            candidates.append(col)

    def _priority_key(col_name: str) -> tuple[int, str]:
        lower = col_name.lower()
        for idx, keyword in enumerate(PRIORITY_CATEGORY_KEYWORDS):
            if keyword in lower:
                return (idx, lower)
        return (len(PRIORITY_CATEGORY_KEYWORDS), lower)

    return sorted(candidates, key=_priority_key)


def clean_sales_dataframe(
    df: pd.DataFrame,
    customer_col: str,
    sales_col: str,
    order_col: str | None = None,
    date_col: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Validate and clean raw transaction rows without crashing on messy inputs."""
    cleaned = df.copy()
    total_input_rows = len(cleaned)

    # Normalize customer identifiers and remove empty strings
    cleaned[customer_col] = cleaned[customer_col].astype("string").str.strip()
    cleaned.loc[cleaned[customer_col] == "", customer_col] = pd.NA

    # Strip common currency symbols and thousands separators before numeric conversion
    if pd.api.types.is_string_dtype(cleaned[sales_col]) or pd.api.types.is_object_dtype(cleaned[sales_col]):
        raw_sales = (
            cleaned[sales_col]
            .astype("string")
            .str.replace(r"[₹$€£,\s]", "", regex=True)
        )
        cleaned[sales_col] = pd.to_numeric(raw_sales, errors="coerce")
    else:
        cleaned[sales_col] = pd.to_numeric(cleaned[sales_col], errors="coerce")

    cleaned.replace([np.inf, -np.inf], np.nan, inplace=True)
    cleaned = cleaned.dropna(subset=[customer_col, sales_col]).copy()
    cleaned[customer_col] = cleaned[customer_col].astype(str)

    valid_order_col = bool(order_col and order_col != "None" and order_col in cleaned.columns)
    if valid_order_col and order_col is not None:
        cleaned[order_col] = cleaned[order_col].astype("string").str.strip()

    valid_date_col = bool(date_col and date_col != "None" and date_col in cleaned.columns)
    has_valid_dates = False
    valid_date_rows = 0
    invalid_date_rows = 0

    if valid_date_col and date_col is not None:
        cleaned[date_col] = pd.to_datetime(
            cleaned[date_col],
            errors="coerce",
            format="mixed",
        )
        valid_date_rows = int(cleaned[date_col].notna().sum())
        invalid_date_rows = int(cleaned[date_col].isna().sum())
        has_valid_dates = valid_date_rows > 0

    status = {
        "total_input_rows": total_input_rows,
        "valid_rows": len(cleaned),
        "dropped_rows": total_input_rows - len(cleaned),
        "has_valid_order_col": valid_order_col,
        "date_col_selected": valid_date_col,
        "has_valid_dates": has_valid_dates,
        "valid_date_rows": valid_date_rows,
        "invalid_date_rows": invalid_date_rows,
    }
    return cleaned, status


def _count_orders(df: pd.DataFrame, order_col: str | None) -> int:
    """Count distinct orders when Order ID is mapped, otherwise fall back to row count."""
    if order_col and order_col != "None" and order_col in df.columns:
        non_null_orders = df[order_col].dropna()
        if not non_null_orders.empty:
            return int(non_null_orders.nunique())
    return int(len(df))


def compute_spending_metrics(
    df: pd.DataFrame,
    customer_col: str,
    sales_col: str,
    order_col: str | None = None,
) -> dict[str, float | int]:
    """Calculate core spending, order value, and revenue concentration KPIs."""
    if df.empty:
        return {
            "total_spend": 0.0,
            "total_customers": 0,
            "total_orders": 0,
            "avg_spend_per_customer": 0.0,
            "median_spend_per_customer": 0.0,
            "avg_order_value": 0.0,
            "top_10_pct_share": 0.0,
            "top_20_pct_share": 0.0,
            "top_10_customers_share": 0.0,
        }

    total_spend = float(df[sales_col].sum())
    customer_totals = (
        df.groupby(customer_col)[sales_col]
        .sum()
        .sort_values(ascending=False)
    )
    total_customers = int(len(customer_totals))
    total_orders = _count_orders(df, order_col)

    avg_spend_per_customer = total_spend / total_customers if total_customers > 0 else 0.0
    median_spend_per_customer = float(customer_totals.median()) if total_customers > 0 else 0.0
    avg_order_value = total_spend / total_orders if total_orders > 0 else 0.0

    if total_spend > 0 and total_customers > 0:
        top_10_pct_n = max(1, int(np.ceil(total_customers * 0.10)))
        top_20_pct_n = max(1, int(np.ceil(total_customers * 0.20)))
        top_10_n = min(10, total_customers)

        top_10_pct_share = float(customer_totals.iloc[:top_10_pct_n].sum() / total_spend * 100.0)
        top_20_pct_share = float(customer_totals.iloc[:top_20_pct_n].sum() / total_spend * 100.0)
        top_10_customers_share = float(customer_totals.iloc[:top_10_n].sum() / total_spend * 100.0)
    else:
        top_10_pct_share = 0.0
        top_20_pct_share = 0.0
        top_10_customers_share = 0.0

    return {
        "total_spend": total_spend,
        "total_customers": total_customers,
        "total_orders": total_orders,
        "avg_spend_per_customer": avg_spend_per_customer,
        "median_spend_per_customer": median_spend_per_customer,
        "avg_order_value": avg_order_value,
        "top_10_pct_share": top_10_pct_share,
        "top_20_pct_share": top_20_pct_share,
        "top_10_customers_share": top_10_customers_share,
    }


def compute_category_breakdown(
    df: pd.DataFrame,
    group_col: str,
    sales_col: str,
    customer_col: str,
    order_col: str | None = None,
    top_n: int = 12,
) -> pd.DataFrame:
    """Aggregate spend, revenue share, customer count, and AOV by a categorical column."""
    if df.empty or group_col not in df.columns:
        return pd.DataFrame()

    temp = df.copy()
    temp[group_col] = temp[group_col].astype("string").fillna("Unknown").str.strip()
    temp.loc[temp[group_col] == "", group_col] = "Unknown"

    use_order_col = bool(order_col and order_col != "None" and order_col in temp.columns)

    if use_order_col and order_col is not None:
        grouped = temp.groupby(group_col, as_index=False).agg(
            Total_Spend=(sales_col, "sum"),
            Customer_Count=(customer_col, "nunique"),
            Order_Count=(order_col, "nunique"),
            Transactions=(sales_col, "size"),
        )
    else:
        grouped = temp.groupby(group_col, as_index=False).agg(
            Total_Spend=(sales_col, "sum"),
            Customer_Count=(customer_col, "nunique"),
            Order_Count=(sales_col, "size"),
            Transactions=(sales_col, "size"),
        )

    total_spend = float(grouped["Total_Spend"].sum())
    grouped["Revenue_Share_Pct"] = (
        grouped["Total_Spend"] / total_spend * 100.0 if total_spend != 0 else 0.0
    )
    grouped["Avg_Spend_Per_Customer"] = np.where(
        grouped["Customer_Count"] > 0,
        grouped["Total_Spend"] / grouped["Customer_Count"],
        0.0,
    )
    grouped["Avg_Order_Value"] = np.where(
        grouped["Order_Count"] > 0,
        grouped["Total_Spend"] / grouped["Order_Count"],
        0.0,
    )

    return grouped.sort_values("Total_Spend", ascending=False).head(top_n).reset_index(drop=True)


def build_customer_features(
    df: pd.DataFrame,
    customer_col: str,
    sales_col: str,
    order_col: str | None = None,
    date_col: str | None = None,
) -> tuple[pd.DataFrame, bool]:
    """Aggregate per-customer spending, frequency, order value, and optional recency."""
    if df.empty:
        return pd.DataFrame(), False

    use_order_col = bool(order_col and order_col != "None" and order_col in df.columns)
    if use_order_col and order_col is not None:
        customer_df = df.groupby(customer_col, as_index=False).agg(
            Total_Spend=(sales_col, "sum"),
            Order_Count=(order_col, "nunique"),
            Transaction_Count=(sales_col, "size"),
            Avg_Transaction_Value=(sales_col, "mean"),
        )
    else:
        # Convert columns used for calculations into numeric values
        df = df.copy()

        df[sales_col] = pd.to_numeric(df[sales_col], errors="coerce")

        df = df.dropna(subset=[customer_col, sales_col])
        customer_df = df.groupby(customer_col, as_index=False).agg(
            Total_Spend=(sales_col, "sum"),
            Order_Count=(sales_col, "size"),
            Transaction_Count=(sales_col, "size"),
            Avg_Transaction_Value=(sales_col, "mean"),
        )

    # Guard against Order_Count == 0 when an Order ID column has all nulls for a customer
    customer_df["Order_Count"] = customer_df["Order_Count"].where(
        customer_df["Order_Count"] > 0,
        customer_df["Transaction_Count"],
    )
    customer_df["Avg_Order_Value"] = np.where(
        customer_df["Order_Count"] > 0,
        customer_df["Total_Spend"] / customer_df["Order_Count"],
        0.0,
    )

    has_valid_dates = (
        bool(date_col and date_col != "None" and date_col in df.columns)
        and pd.api.types.is_datetime64_any_dtype(df[date_col])
        and bool(df[date_col].notna().any())
    )

    if has_valid_dates and date_col is not None:
        dated_rows = df.dropna(subset=[date_col])
        reference_date = dated_rows[date_col].max()
        recency_df = dated_rows.groupby(customer_col, as_index=False).agg(
            Last_Purchase_Date=(date_col, "max"),
            First_Purchase_Date=(date_col, "min"),
        )
        recency_df["Recency_Days"] = (
            reference_date - recency_df["Last_Purchase_Date"]
        ).dt.days.astype(float)

        customer_df = customer_df.merge(recency_df, on=customer_col, how="left")
        fallback_recency = float(customer_df["Recency_Days"].max()) if customer_df["Recency_Days"].notna().any() else 0.0
        customer_df["Recency_Days"] = customer_df["Recency_Days"].fillna(fallback_recency)

    customer_df = customer_df.sort_values("Total_Spend", ascending=False).reset_index(drop=True)
    return customer_df, has_valid_dates


def _label_clusters_by_value(
    customer_df: pd.DataFrame,
    cluster_col: str,
    effective_k: int,
    has_valid_dates: bool,
) -> dict[int, str]:
    """Rank clusters from highest to lowest business value and map readable labels."""
    agg_dict: dict[str, tuple[str, str]] = {
        "mean_spend": ("Total_Spend", "mean"),
        "mean_orders": ("Order_Count", "mean"),
        "mean_aov": ("Avg_Order_Value", "mean"),
    }
    if has_valid_dates and "Recency_Days" in customer_df.columns:
        agg_dict["mean_recency"] = ("Recency_Days", "mean")

    cluster_stats = customer_df.groupby(cluster_col).agg(**agg_dict)

    # Normalize each metric to [0, 1] across clusters so scales stay balanced
    def _minmax(series: pd.Series) -> pd.Series:
        span = series.max() - series.min()
        if span == 0:
            return pd.Series(0.5, index=series.index)
        return (series - series.min()) / span

    score = (
        0.50 * _minmax(cluster_stats["mean_spend"])
        + 0.30 * _minmax(cluster_stats["mean_orders"])
        + 0.20 * _minmax(cluster_stats["mean_aov"])
    )
    if "mean_recency" in cluster_stats.columns:
        # Lower recency (more recent purchase) adds positively to customer value
        score = 0.80 * score + 0.20 * (1.0 - _minmax(cluster_stats["mean_recency"]))

    ordered_clusters = score.sort_values(ascending=False).index.tolist()
    labels = SEGMENT_LABEL_MAP.get(
        effective_k,
        [f"Segment {idx + 1}" for idx in range(effective_k)],
    )
    return {
        int(cluster_id): labels[rank]
        for rank, cluster_id in enumerate(ordered_clusters)
    }


def segment_customers_kmeans(
    customer_df: pd.DataFrame,
    n_clusters: int = 4,
    has_valid_dates: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Segment customers using StandardScaler + K-Means and assign business labels."""
    if customer_df.empty:
        return customer_df.copy(), {
            "requested_k": n_clusters,
            "effective_k": 0,
            "features_used": [],
            "note": "No customer records available for clustering.",
        }

    segmented = customer_df.copy()
    features = ["Total_Spend", "Order_Count", "Avg_Order_Value"]
    if has_valid_dates and "Recency_Days" in segmented.columns:
        features.append("Recency_Days")

    feature_frame = segmented[features].fillna(0.0)
    unique_points = len(feature_frame.drop_duplicates())
    effective_k = min(int(n_clusters), unique_points)

    if len(segmented) < 2 or effective_k < 2:
        segmented["Cluster_ID"] = 0
        segmented["Segment"] = "Single Segment (Identical Metrics)" if len(segmented) >= 2 else "Champions / High-Value"
        note = (
            "Fewer than 2 distinct customer profiles found; all customers placed in one group."
        )
        return segmented, {
            "requested_k": n_clusters,
            "effective_k": 1,
            "features_used": features,
            "note": note,
        }

    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_frame)

    model = KMeans(n_clusters=effective_k, random_state=42, n_init=10)
    segmented["Cluster_ID"] = model.fit_predict(scaled_features)

    label_mapping = _label_clusters_by_value(
        segmented,
        cluster_col="Cluster_ID",
        effective_k=effective_k,
        has_valid_dates=has_valid_dates,
    )
    segmented["Segment"] = segmented["Cluster_ID"].map(label_mapping)

    note = None
    if effective_k < n_clusters:
        note = (
            f"Requested {n_clusters} clusters, adjusted to {effective_k} "
            "based on the number of distinct customer profiles."
        )

    return segmented, {
        "requested_k": n_clusters,
        "effective_k": effective_k,
        "features_used": features,
        "note": note,
    }


def summarize_segments(
    customer_df: pd.DataFrame,
    has_valid_dates: bool = False,
) -> pd.DataFrame:
    """Build a segment-level summary table of customer counts, share, and averages."""
    if customer_df.empty or "Segment" not in customer_df.columns:
        return pd.DataFrame()

    summary = customer_df.groupby("Segment", as_index=False).agg(
        Customer_Count=("Segment", "size"),
        Total_Spend=("Total_Spend", "sum"),
        Avg_Spend_Per_Customer=("Total_Spend", "mean"),
        Avg_Order_Count=("Order_Count", "mean"),
        Avg_Order_Value=("Avg_Order_Value", "mean"),
    )

    if has_valid_dates and "Recency_Days" in customer_df.columns:
        recency_avg = (
            customer_df.groupby("Segment", as_index=False)["Recency_Days"]
            .mean()
            .rename(columns={"Recency_Days": "Avg_Recency_Days"})
        )
        summary = summary.merge(recency_avg, on="Segment", how="left")

    total_customers = float(summary["Customer_Count"].sum())
    total_spend = float(summary["Total_Spend"].sum())

    summary["Customer_Share_Pct"] = (
        summary["Customer_Count"] / total_customers * 100.0 if total_customers > 0 else 0.0
    )
    summary["Revenue_Share_Pct"] = (
        summary["Total_Spend"] / total_spend * 100.0 if total_spend != 0 else 0.0
    )

    ordered_cols = [
        "Segment",
        "Customer_Count",
        "Customer_Share_Pct",
        "Total_Spend",
        "Revenue_Share_Pct",
        "Avg_Spend_Per_Customer",
        "Avg_Order_Count",
        "Avg_Order_Value",
    ]
    if "Avg_Recency_Days" in summary.columns:
        ordered_cols.append("Avg_Recency_Days")

    return summary[ordered_cols].sort_values("Total_Spend", ascending=False).reset_index(drop=True)


def _safe_quantile_score(series: pd.Series, bins: int = 5, reverse: bool = False) -> pd.Series:
    """Score a numeric Series from 1 to 5 safely even with ties or small sample sizes."""
    if series.empty:
        return pd.Series(dtype="int64")

    if series.nunique(dropna=True) < 2:
        return pd.Series(3, index=series.index, dtype="int64")

    effective_bins = min(bins, len(series))
    # Ranking breaks ties deterministically so pd.qcut never fails on duplicate bin edges
    ranked = series.rank(method="first")
    if reverse:
        labels = list(range(effective_bins, 0, -1))
    else:
        labels = list(range(1, effective_bins + 1))

    scored = pd.qcut(ranked, q=effective_bins, labels=labels)
    return scored.astype(int)


def _assign_rfm_segment(row: pd.Series) -> str:
    """Map R, F, M scores (1-5) into standard RFM customer action segments."""
    r = int(row["R_Score"])
    f = int(row["F_Score"])
    m = int(row["M_Score"])

    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 3 and m >= 3:
        return "Loyal Customers"
    if r >= 4 and f <= 2:
        return "Recent / New Customers"
    if r >= 3 and f >= 2:
        return "Potential Loyalists"
    if r <= 2 and f >= 4 and m >= 4:
        return "Cannot Lose Them"
    if r <= 2 and f >= 3:
        return "At Risk"
    if r == 2 and f <= 2:
        return "Need Attention"
    if r == 1 and f <= 2 and m <= 2:
        return "Hibernating"
    return "About to Sleep"


def _assign_fm_fallback_segment(row: pd.Series) -> str:
    """Fallback segmentation using only Frequency and Monetary when Order Date is unavailable."""
    f = int(row["F_Score"])
    m = int(row["M_Score"])
    if f >= 4 and m >= 4:
        return "High-Value Frequent"
    if m >= 4:
        return "High-Spend Occasional"
    if f >= 3 and m >= 3:
        return "Regular Buyers"
    if f <= 2 and m <= 2:
        return "Low Engagement"
    return "Developing Buyers"


def compute_rfm_analysis(
    df: pd.DataFrame,
    customer_col: str,
    sales_col: str,
    order_col: str | None = None,
    date_col: str | None = None,
) -> tuple[pd.DataFrame, bool, str]:
    """Compute Recency, Frequency, Monetary metrics, 1-5 scores, and RFM segments."""
    if df.empty:
        return pd.DataFrame(), False, "No valid transaction records available for RFM analysis."

    use_order_col = bool(order_col and order_col != "None" and order_col in df.columns)
    has_valid_dates = (
        bool(date_col and date_col != "None" and date_col in df.columns)
        and pd.api.types.is_datetime64_any_dtype(df[date_col])
        and bool(df[date_col].notna().any())
    )

    if has_valid_dates and date_col is not None:
        dated_df = df.dropna(subset=[date_col]).copy()
        reference_date = dated_df[date_col].max() + pd.Timedelta(days=1)

        if use_order_col and order_col is not None:
            rfm = dated_df.groupby(customer_col, as_index=False).agg(
                Last_Purchase_Date=(date_col, "max"),
                Frequency=(order_col, "nunique"),
                Monetary=(sales_col, "sum"),
                Row_Count=(sales_col, "size"),
            )
            rfm["Frequency"] = rfm["Frequency"].where(rfm["Frequency"] > 0, rfm["Row_Count"])
            rfm.drop(columns=["Row_Count"], inplace=True)
        else:
            rfm = dated_df.groupby(customer_col, as_index=False).agg(
                Last_Purchase_Date=(date_col, "max"),
                Frequency=(sales_col, "size"),
                Monetary=(sales_col, "sum"),
            )

        rfm["Recency_Days"] = (reference_date - rfm["Last_Purchase_Date"]).dt.days.astype(int)
        rfm["R_Score"] = _safe_quantile_score(rfm["Recency_Days"], bins=5, reverse=True)
        rfm["F_Score"] = _safe_quantile_score(rfm["Frequency"], bins=5, reverse=False)
        rfm["M_Score"] = _safe_quantile_score(rfm["Monetary"], bins=5, reverse=False)
        rfm["RFM_Score"] = (
            rfm["R_Score"].astype(str)
            + rfm["F_Score"].astype(str)
            + rfm["M_Score"].astype(str)
        )
        rfm["RFM_Total"] = rfm["R_Score"] + rfm["F_Score"] + rfm["M_Score"]
        rfm["RFM_Segment"] = rfm.apply(_assign_rfm_segment, axis=1)

        rfm = rfm.sort_values(["RFM_Total", "Monetary"], ascending=[False, False]).reset_index(drop=True)
        skipped_rows = len(df) - len(dated_df)
        message = (
            f"RFM scores computed on {len(dated_df):,} dated records "
            f"(reference date: {reference_date.strftime('%Y-%m-%d')})."
        )
        if skipped_rows > 0:
            message += f" {skipped_rows:,} rows with invalid/missing dates were excluded from RFM."
        return rfm, True, message

    # Fallback: Frequency & Monetary scoring when no valid Order Date column is available
    if use_order_col and order_col is not None:
        fm = df.groupby(customer_col, as_index=False).agg(
            Frequency=(order_col, "nunique"),
            Monetary=(sales_col, "sum"),
            Row_Count=(sales_col, "size"),
        )
        fm["Frequency"] = fm["Frequency"].where(fm["Frequency"] > 0, fm["Row_Count"])
        fm.drop(columns=["Row_Count"], inplace=True)
    else:
        fm = df.groupby(customer_col, as_index=False).agg(
            Frequency=(sales_col, "size"),
            Monetary=(sales_col, "sum"),
        )

    fm["Recency_Days"] = np.nan
    fm["R_Score"] = pd.NA
    fm["F_Score"] = _safe_quantile_score(fm["Frequency"], bins=5, reverse=False)
    fm["M_Score"] = _safe_quantile_score(fm["Monetary"], bins=5, reverse=False)
    fm["RFM_Score"] = "N/A-" + fm["F_Score"].astype(str) + fm["M_Score"].astype(str)
    fm["RFM_Total"] = fm["F_Score"] + fm["M_Score"]
    fm["RFM_Segment"] = fm.apply(_assign_fm_fallback_segment, axis=1)
    fm = fm.sort_values(["RFM_Total", "Monetary"], ascending=[False, False]).reset_index(drop=True)

    guidance = (
        "No valid Order Date column is mapped, so Recency (R) cannot be computed. "
        "Select a valid Order Date column in the sidebar to unlock full R-F-M scoring. "
        "Showing Frequency & Monetary (FM) fallback metrics below."
    )
    return fm, False, guidance


def merge_segmentation_and_rfm(
    customer_df: pd.DataFrame,
    rfm_df: pd.DataFrame,
    customer_col: str,
) -> pd.DataFrame:
    """Combine K-Means segmentation output with RFM scores into one exportable customer report."""
    if customer_df.empty:
        return rfm_df.copy()
    if rfm_df.empty:
        return customer_df.copy()

    rfm_cols = [
        col
        for col in [
            customer_col,
            "Recency_Days",
            "Frequency",
            "Monetary",
            "R_Score",
            "F_Score",
            "M_Score",
            "RFM_Score",
            "RFM_Total",
            "RFM_Segment",
        ]
        if col in rfm_df.columns
    ]
    # Avoid duplicating Recency_Days if already present on customer_df
    if "Recency_Days" in customer_df.columns and "Recency_Days" in rfm_cols:
        rfm_cols = [col for col in rfm_cols if col != "Recency_Days"]

    merged = customer_df.merge(rfm_df[rfm_cols], on=customer_col, how="left")
    return merged


def build_summary_report_text(
    spending_metrics: dict[str, float | int],
    segment_summary: pd.DataFrame,
    rfm_df: pd.DataFrame,
    has_valid_dates: bool,
    currency_symbol: str = "₹",
) -> str:
    """Generate a concise plain-text executive summary report for download."""
    lines = [
        "CUSTOMER ANALYTICS & SEGMENTATION SUMMARY REPORT",
        "=" * 52,
        "",
        "1. OVERALL SPENDING METRICS",
        f"   - Total Customers: {int(spending_metrics.get('total_customers', 0)):,}",
        f"   - Total Orders: {int(spending_metrics.get('total_orders', 0)):,}",
        f"   - Total Spend: {format_currency(spending_metrics.get('total_spend', 0.0), currency_symbol)}",
        f"   - Average Spend per Customer: {format_currency(spending_metrics.get('avg_spend_per_customer', 0.0), currency_symbol)}",
        f"   - Median Spend per Customer: {format_currency(spending_metrics.get('median_spend_per_customer', 0.0), currency_symbol)}",
        f"   - Average Order Value (AOV): {format_currency(spending_metrics.get('avg_order_value', 0.0), currency_symbol)}",
        f"   - Top 10% Spenders Revenue Share: {spending_metrics.get('top_10_pct_share', 0.0):.1f}%",
        f"   - Top 20% Spenders Revenue Share: {spending_metrics.get('top_20_pct_share', 0.0):.1f}%",
        "",
        "2. K-MEANS CUSTOMER SEGMENTS",
    ]

    if segment_summary.empty:
        lines.append("   No segment data available.")
    else:
        for _, row in segment_summary.iterrows():
            lines.append(
                f"   - {row['Segment']}: "
                f"{int(row['Customer_Count']):,} customers ({row['Customer_Share_Pct']:.1f}%), "
                f"Total Spend {format_currency(row['Total_Spend'], currency_symbol)} "
                f"({row['Revenue_Share_Pct']:.1f}%), "
                f"Avg Spend {format_currency(row['Avg_Spend_Per_Customer'], currency_symbol)}, "
                f"Avg Orders {row['Avg_Order_Count']:.1f}, "
                f"Avg AOV {format_currency(row['Avg_Order_Value'], currency_symbol)}"
            )

    lines.extend(["", "3. RFM ANALYSIS SUMMARY"])
    if rfm_df.empty:
        lines.append("   No RFM data available.")
    else:
        mode = "Full RFM (with Recency)" if has_valid_dates else "Frequency & Monetary Fallback (No Order Date)"
        lines.append(f"   - Mode: {mode}")
        rfm_counts = rfm_df["RFM_Segment"].value_counts()
        for seg_name, count in rfm_counts.items():
            pct = count / len(rfm_df) * 100.0
            lines.append(f"   - {seg_name}: {int(count):,} customers ({pct:.1f}%)")

    lines.append("")
    return "\n".join(lines)
