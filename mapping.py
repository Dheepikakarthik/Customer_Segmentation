"""Simple column mapping: auto-detect, explain in plain words, show an example."""
import re

import pandas as pd
import streamlit as st

GROUP_LEVELS = {3: "3 groups: quick overview", 4: "4 groups: recommended", 5: "5 groups: more detail",
                6: "6 groups: most detail"}

# key: (question, other column names to look for, required)
FIELDS = {
    "customer_col": ("Who bought? (customer)", ["customerid", "custid", "clientid", "userid", "customername", "customer"], True),
    "sales_col": ("How much did they pay? (amount)", ["sales", "revenue", "totalamount", "amount", "totalspend", "totalprice", "total"], True),
    "date_col": ("When? (order date)", ["orderdate", "purchasedate", "invoicedate", "transactiondate", "date"], False),
    "order_col": ("Which order? (order number)", ["orderid", "ordernumber", "orderno", "invoiceid", "invoiceno", "transactionid"], False),
}


def guess(columns: list[str], aliases: list[str]) -> str | None:
    names = {c: re.sub(r"[^a-z]", "", str(c).lower()) for c in columns}
    for exact in (True, False):
        for alias in aliases:
            for column, name in names.items():
                if (name == alias if exact else alias in name) and "person" not in name:
                    return column
    return None


def column_controls(df: pd.DataFrame) -> dict | None:
    columns = df.columns.tolist()
    found = {key: guess(columns, f[1]) for key, f in FIELDS.items()}
    ready = found["customer_col"] is not None and found["sales_col"] is not None
    chosen = {}
    title = "✅ Columns matched (click to change)" if ready else "⚠️ Match your columns"
    with st.sidebar.expander(title, expanded=not ready):
        for key, (question, _, required) in FIELDS.items():
            options = columns if required else ["None"] + columns
            default = found[key] if required else found[key] or "None"
            wkey = f"{key}_{'|'.join(map(str, columns))}"
            first = options.index(default) if default in options else None
            value = st.selectbox(
                question, options, index=None if wkey in st.session_state else first,
                placeholder="Choose a column", key=wkey,
            )
            if value not in (None, "None"):
                examples = df[value].dropna().astype(str).head(2).tolist()
                st.caption("Example: " + ", ".join(examples))
            elif not required:
                st.caption("Optional. Leave as None if you don't have it.")
            chosen[key] = value

    chosen["currency_symbol"] = st.sidebar.selectbox("Currency", ["₹", "$", "€", "£"], key="currency",
                                                       index=None if "currency" in st.session_state else 0)
    chosen["n_clusters"] = st.sidebar.selectbox(
        "How detailed should the customer groups be?", list(GROUP_LEVELS), key="n_groups", index=None if "n_groups" in st.session_state else 1,
        format_func=GROUP_LEVELS.get,
        help="Customers who shop alike are put in the same group, for example best customers, regular buyers and "
             "customers who are slipping away. Fewer groups are easier to read. More groups let you aim offers more precisely.")
    st.sidebar.caption("Not sure? Keep “recommended”. Choose fewer groups for a quick overview, more groups to target offers.")

    if not chosen["customer_col"] or not chosen["sales_col"]:
        st.info("Choose the customer and amount columns in the sidebar to continue.")
        return None
    if chosen["customer_col"] == chosen["sales_col"]:
        st.warning("Customer and amount must be two different columns.")
        return None
    return chosen