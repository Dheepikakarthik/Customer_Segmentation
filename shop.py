"""Shop data: products, discounts, purchases, the analysis that feeds both portals, and Excel export."""
from __future__ import annotations

import io
import re
from datetime import date

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.metrics.pairwise import cosine_similarity

from analytics import (SEGMENT_COLORS, build_customer_features, clean_sales_dataframe, compute_rfm_analysis,
                       segment_customers_kmeans)
from auth import connect
from churn import predict_churn
from insights import build_insights

ALL_CUSTOMERS = "All customers"
SEGMENTS = [ALL_CUSTOMERS] + [s for s in SEGMENT_COLORS if not s.startswith("Single")]
# Customers see a friendly tier instead of the internal segment name.
TIERS = {
    "Champions / High-Value": "Platinum Member", "Loyal Customers": "Gold Member",
    "Potential / Mid-Tier": "Silver Member", "Promising": "Rising Member",
    "Need Attention": "Valued Member", "At-Risk / Low Engagement": "Welcome-back Member",
}
CHURN_WINDOW_DAYS = 90


# ------------------------------------------------------------------ database

def init_shop() -> None:
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            category TEXT NOT NULL DEFAULT 'General', price REAL NOT NULL CHECK (price > 0),
            stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0), created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS discounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER REFERENCES products(id),
            segment TEXT NOT NULL DEFAULT 'All customers', percent REAL NOT NULL CHECK (percent > 0 AND percent <= 90),
            start_date TEXT NOT NULL, end_date TEXT NOT NULL, note TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT NOT NULL, customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL CHECK (quantity > 0),
            unit_price REAL NOT NULL, discount_pct REAL NOT NULL DEFAULT 0, amount REAL NOT NULL,
            order_date TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_purchases_customer ON purchases(customer_id);
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_ref TEXT NOT NULL, customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL CHECK (quantity > 0),
            unit_price REAL NOT NULL, discount_pct REAL NOT NULL DEFAULT 0, amount REAL NOT NULL,
            delivery_option TEXT NOT NULL DEFAULT 'Home delivery', address TEXT DEFAULT '', phone TEXT DEFAULT '',
            customer_note TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'New', delivery_date TEXT,
            delivery_method TEXT DEFAULT '', shop_note TEXT DEFAULT '', purchase_id INTEGER,
            placed_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
        """)
        if "image" not in {r[1] for r in conn.execute("PRAGMA table_info(products)")}:
            conn.execute("ALTER TABLE products ADD COLUMN image BLOB")  # upgrade an older database in place


def _read(sql: str, params: tuple = ()) -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def data_version() -> tuple:
    """Changes whenever a sale or product is added, so cached analysis refreshes itself."""
    with connect() as conn:
        a = conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM purchases").fetchone()
        b = conn.execute("SELECT COUNT(*), COALESCE(SUM(stock), 0) FROM products").fetchone()
    return (*a, *b)


# ------------------------------------------------------------------ products

def add_product(name: str, category: str, price: float, stock: int, image: bytes | None = None) -> tuple[bool, str]:
    name, category = name.strip(), category.strip() or "General"
    if not name:
        return False, "Please give the product a name."
    if price <= 0:
        return False, "The price must be above zero."
    try:
        with connect() as conn:
            pid = conn.execute("INSERT INTO products (name, category, price, stock) VALUES (?, ?, ?, ?)",
                               (name, category, float(price), int(stock))).lastrowid
    except Exception:
        return False, f"A product called “{name}” already exists."
    if image:
        ok, msg = set_product_image(pid, image)
        if not ok:
            return True, f"Added {name}, but the photo was not saved: {msg}"
    return True, f"Added {name}."


# ------------------------------------------------------------------ product photos

MAX_IMAGE_BYTES = 8 * 1024 * 1024


def _prepare_image(data: bytes) -> bytes:
    """Check it is a real picture, straighten phone photos, and shrink it so the shop stays fast."""
    from PIL import Image, ImageOps
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("The photo is bigger than 8 MB. Please choose a smaller one.")
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        flat = Image.new("RGB", img.size, "white")
        flat.paste(img, mask=img.split()[-1])
        img = flat
    else:
        img = img.convert("RGB")
    img.thumbnail((1000, 1000))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()


def set_product_image(product_id: int, data: bytes) -> tuple[bool, str]:
    try:
        prepared = _prepare_image(data)
    except ValueError as exc:
        return False, str(exc)
    except Exception:
        return False, "That file is not a picture we can read. Please use a JPG, PNG or WEBP photo."
    with connect() as conn:
        conn.execute("UPDATE products SET image = ? WHERE id = ?", (prepared, int(product_id)))
    return True, "Photo saved."


def clear_product_image(product_id: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE products SET image = NULL WHERE id = ?", (int(product_id),))


def product_image(product_id: int) -> bytes | None:
    with connect() as conn:
        row = conn.execute("SELECT image FROM products WHERE id = ?", (int(product_id),)).fetchone()
    return bytes(row[0]) if row and row[0] else None


def update_product(pid: int, category: str, price: float, stock: int) -> None:
    if price <= 0 or stock < 0:
        return
    with connect() as conn:
        conn.execute("UPDATE products SET category = ?, price = ?, stock = ? WHERE id = ?",
                     (str(category).strip() or "General", float(price), int(stock), int(pid)))


def products_df() -> pd.DataFrame:
    return _read("SELECT id, name, category, price, stock FROM products ORDER BY name")


# ------------------------------------------------------------------ discounts

def add_discount(product_id: int | None, segment: str, percent: float, start: date, end: date,
                 note: str = "") -> tuple[bool, str]:
    if end < start:
        return False, "The end date must be on or after the start date."
    if segment not in SEGMENTS:
        return False, "Unknown customer group."
    with connect() as conn:
        conn.execute("INSERT INTO discounts (product_id, segment, percent, start_date, end_date, note) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     (product_id, segment, float(percent), start.isoformat(), end.isoformat(), note.strip()))
    return True, "Discount saved."


def delete_discount(discount_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM discounts WHERE id = ?", (int(discount_id),))


def discounts_df(today: date | None = None) -> pd.DataFrame:
    today = (today or date.today()).isoformat()
    df = _read("""SELECT d.id, d.product_id, COALESCE(p.name, 'All products') AS product, p.price AS price,
                         d.segment, d.percent, d.start_date, d.end_date, d.note
                  FROM discounts d LEFT JOIN products p ON p.id = d.product_id ORDER BY d.start_date DESC, d.id DESC""")
    df["status"] = np.where(df["end_date"] < today, "Expired", np.where(df["start_date"] > today, "Upcoming", "Active"))
    return df


def best_discount_pct(product_id: int, segment: str | None, today: date | None = None) -> float:
    d = discounts_df(today)
    d = d[(d["status"] == "Active") & (d["product_id"].isna() | (d["product_id"] == product_id))
          & d["segment"].isin([ALL_CUSTOMERS] + ([segment] if segment else []))]
    return float(d["percent"].max()) if not d.empty else 0.0


# ------------------------------------------------------------------ purchases

def record_sale(customer_id: str, product_id: int, quantity: int, discount_pct: float, when: date,
                order_id: str = "") -> tuple[bool, str]:
    customer_id = customer_id.strip()
    if not customer_id:
        return False, "Please choose or type a customer ID."
    if quantity < 1:
        return False, "Quantity must be at least 1."
    discount_pct = min(max(float(discount_pct), 0.0), 90.0)
    with connect() as conn:
        row = conn.execute("SELECT price, name FROM products WHERE id = ?", (int(product_id),)).fetchone()
        if not row:
            return False, "That product no longer exists."
        price, name = row
        taken = conn.execute("UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                             (quantity, int(product_id), quantity)).rowcount
        if not taken:
            return False, f"Not enough stock for {name}."
        order_id = order_id.strip() or "ORD-%05d" % (conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM purchases").fetchone()[0])
        amount = round(quantity * price * (1 - discount_pct / 100), 2)
        conn.execute("INSERT INTO purchases (order_id, customer_id, product_id, quantity, unit_price, discount_pct, "
                     "amount, order_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (order_id, customer_id, int(product_id), int(quantity), price, discount_pct, amount,
                      when.isoformat()))
    return True, f"Recorded {quantity} × {name} for {customer_id} ({amount:,.2f})."


def purchases_df() -> pd.DataFrame:
    return _read("""SELECT pu.id, pu.order_id AS "Order ID", pu.order_date AS "Order Date",
                           pu.customer_id AS "Customer ID", pu.product_id AS "Product ID", p.name AS "Product",
                           p.category AS "Category", pu.quantity AS "Quantity", pu.unit_price AS "Unit Price",
                           pu.discount_pct AS "Discount %", pu.amount AS "Sales"
                    FROM purchases pu JOIN products p ON p.id = pu.product_id ORDER BY pu.order_date DESC, pu.id DESC""")


def sales_frame() -> pd.DataFrame:
    """Purchases shaped like an uploaded CSV, so every existing dashboard page can use it."""
    return purchases_df().drop(columns=["id", "Product ID"])


def customer_purchases(customer_id: str) -> pd.DataFrame:
    """Only this customer's own rows. Customers are never given anyone else's data."""
    return _read("""SELECT pu.order_date AS "Date", pu.order_id AS "Order", p.name AS "Product", p.category AS "Category",
                           pu.quantity AS "Qty", pu.unit_price AS "Price", pu.discount_pct AS "Discount %",
                           pu.amount AS "Paid", pu.product_id AS product_id
                    FROM purchases pu JOIN products p ON p.id = pu.product_id
                    WHERE pu.customer_id = ? ORDER BY pu.order_date DESC, pu.id DESC""", (customer_id,))


def customers_with_purchases() -> set[str]:
    with connect() as conn:
        return {r[0] for r in conn.execute("SELECT DISTINCT customer_id FROM purchases")}


# ------------------------------------------------------------------ customer orders

ORDER_STATUSES = ["New", "Confirmed", "Packed", "Out for delivery", "Ready for pickup", "Delivered", "Cancelled"]
OPEN_STATUSES = ["Confirmed", "Packed", "Out for delivery", "Ready for pickup"]
DELIVERY_OPTIONS = ["Home delivery", "Pick up from shop"]
DELIVERY_METHODS = {"Home delivery": ["Shop's own delivery", "Courier", "Local rider"],
                    "Pick up from shop": ["Pick up at shop"]}

_ORDER_SQL = """SELECT o.id, o.order_ref AS ref, o.customer_id, o.product_id, p.name AS product, o.quantity, o.unit_price,
                       o.discount_pct, o.amount, o.delivery_option, o.address, o.phone, o.customer_note, o.status,
                       o.delivery_date, o.delivery_method, o.shop_note, o.placed_at, o.updated_at
                FROM orders o JOIN products p ON p.id = o.product_id"""


def place_order(customer_id: str, product_id: int, quantity: int, option: str, address: str = "",
                phone: str = "", note: str = "") -> tuple[bool, str]:
    """A customer orders one product. The stock is set aside straight away and the shop keeper is notified."""
    customer_id = customer_id.strip()
    if not customer_id:
        return False, "Please sign in again."
    if option not in DELIVERY_OPTIONS:
        return False, "Please choose how you want to receive it."
    if not 7 <= len(re.sub(r"\D", "", phone)) <= 15:
        return False, "Please enter a phone number the shop can call."
    if option == DELIVERY_OPTIONS[0] and len(address.strip()) < 8:
        return False, "Please enter your full delivery address."
    quantity = int(quantity)
    if quantity < 1:
        return False, "Quantity must be at least 1."
    pct = best_discount_pct(int(product_id), customer_segment(customer_id))
    with connect() as conn:
        row = conn.execute("SELECT price, name FROM products WHERE id = ?", (int(product_id),)).fetchone()
        if not row:
            return False, "That product is no longer available."
        price, name = row
        if not conn.execute("UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                            (quantity, int(product_id), quantity)).rowcount:
            return False, f"Sorry, there is not enough stock of {name} for that quantity."
        ref = "WEB-%05d" % conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders").fetchone()[0]
        conn.execute("INSERT INTO orders (order_ref, customer_id, product_id, quantity, unit_price, discount_pct, amount, "
                     "delivery_option, address, phone, customer_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (ref, customer_id, int(product_id), quantity, price, pct, round(quantity * price * (1 - pct / 100), 2),
                      option, address.strip(), phone.strip(), note.strip()))
    return True, f"Order {ref} placed. The shop will confirm it and tell you the delivery date."


def _tidy_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Empty database cells become empty text, so 'no delivery date yet' is simply ''."""
    return df.fillna({c: "" for c in ["delivery_date", "delivery_method", "shop_note", "address", "phone", "customer_note"]})


def orders_df() -> pd.DataFrame:
    """Every order, with new ones first. For the shop keeper."""
    df = _tidy_orders(_read(_ORDER_SQL + " ORDER BY o.id DESC"))
    return df.assign(_n=(df["status"] != "New")).sort_values("_n", kind="stable").drop(columns="_n").reset_index(drop=True)


def customer_orders(customer_id: str) -> pd.DataFrame:
    """Only this customer's own orders."""
    return _tidy_orders(_read(_ORDER_SQL + " WHERE o.customer_id = ? ORDER BY o.id DESC", (customer_id,)))


def new_order_count() -> int:
    with connect() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'New'").fetchone()[0])


def update_order(order_id: int, status: str, delivery_date: date | None, method: str, shop_note: str) -> tuple[bool, str]:
    """The shop keeper moves an order along and sets the delivery date and method."""
    if status not in ORDER_STATUSES:
        return False, "Unknown status."
    with connect() as conn:
        row = conn.execute("SELECT status, product_id, quantity, unit_price, discount_pct, amount, customer_id, order_ref, "
                           "purchase_id FROM orders WHERE id = ?", (int(order_id),)).fetchone()
        if not row:
            return False, "That order no longer exists."
        current, pid, qty, unit, pct, amount, customer, ref, purchase_id = row
        if current in ("Delivered", "Cancelled") and status != current:
            return False, f"A {current.lower()} order cannot be changed."
        if status in OPEN_STATUSES and not delivery_date:
            return False, "Please choose a delivery date."
        if status == "Cancelled" and current != "Cancelled":
            conn.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, pid))  # put the stock back
        if status == "Delivered" and current != "Delivered":
            # now it is a real sale, so it joins the purchases that every report is built from
            purchase_id = conn.execute(
                "INSERT INTO purchases (order_id, customer_id, product_id, quantity, unit_price, discount_pct, amount, "
                "order_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (ref, customer, pid, qty, unit, pct, amount, (delivery_date or date.today()).isoformat())).lastrowid
        conn.execute("UPDATE orders SET status = ?, delivery_date = ?, delivery_method = ?, shop_note = ?, purchase_id = ?, "
                     "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                     (status, delivery_date.isoformat() if delivery_date else None, method, shop_note.strip(),
                      purchase_id, int(order_id)))
    return True, f"{ref} is now {status.lower()}."


def cancel_my_order(order_id: int, customer_id: str) -> tuple[bool, str]:
    """A customer can cancel their own order until the shop has confirmed it."""
    with connect() as conn:
        row = conn.execute("SELECT customer_id, status, order_ref FROM orders WHERE id = ?", (int(order_id),)).fetchone()
    if not row or row[0] != customer_id:
        return False, "That order was not found."
    if row[1] != "New":
        return False, "The shop has already started on this order. Please contact the shop to cancel it."
    ok, _ = update_order(order_id, "Cancelled", None, "", "Cancelled by the customer.")
    return ok, f"Order {row[2]} was cancelled." if ok else "Could not cancel the order."


# ------------------------------------------------------------------ what a customer sees

NEW_DAYS = 21  # products added within this many days are marked NEW


def catalogue_df() -> pd.DataFrame:
    """Every product, with a NEW flag for recent arrivals. This is what the customer's Shop tab shows."""
    df = _read("SELECT id, name, category, price, stock, created_at, image IS NOT NULL AS has_image "
               "FROM products ORDER BY name")
    df["has_image"] = df["has_image"].astype(bool)
    age = (pd.Timestamp.now() - pd.to_datetime(df["created_at"], errors="coerce")).dt.days
    df["is_new"] = age.le(NEW_DAYS).fillna(False).astype(bool)
    return df


def offers_for(segment: str | None) -> pd.DataFrame:
    """Live offers this customer can use: offers for their group plus offers for everyone."""
    d = discounts_df()
    groups = [ALL_CUSTOMERS] + ([segment] if segment else [])
    return d[(d["status"] == "Active") & d["segment"].isin(groups)].reset_index(drop=True)


def deal_for(offers: pd.DataFrame, product_id: int) -> dict | None:
    """The best live offer on one product (a product offer or a storewide one), or None."""
    hit = offers[offers["product_id"].isna() | (offers["product_id"] == product_id)]
    if hit.empty:
        return None
    best = hit.sort_values("percent", ascending=False).iloc[0]
    return {"percent": float(best["percent"]), "note": best["note"] or "", "ends": best["end_date"]}


@st.cache_data(show_spinner=False)
def _co_purchase(version: tuple) -> pd.DataFrame:
    """How often two products are bought by the same customers (0 to 1)."""
    p = purchases_df()
    if p.empty:
        return pd.DataFrame()
    basket = (p.pivot_table(index="Customer ID", columns="Product ID", values="Quantity", aggfunc="sum",
                            fill_value=0) > 0).astype(float)
    if basket.shape[1] < 2:
        return pd.DataFrame()
    arr = cosine_similarity(basket.T.values)
    np.fill_diagonal(arr, 0.0)
    return pd.DataFrame(arr, index=basket.columns, columns=basket.columns)


def recommendations_for(customer_id: str, segment: str | None = None, top_n: int = 6) -> list[dict]:
    """Products picked from this customer's own purchases. Always live, so a product the keeper just added
    can appear straight away, and it also works for customers who have not bought anything yet.

    Each product is scored on: the categories the customer buys most, products bought together with
    theirs, price they are comfortable with, what is popular, new arrivals, and live offers for them.
    """
    products = catalogue_df()
    stocked = products[products["stock"] > 0]
    if stocked.empty:
        return []
    sales = purchases_df()
    mine = sales[sales["Customer ID"] == customer_id]
    owned = set(mine["Product ID"])
    offers = offers_for(segment)
    names = products.set_index("id")["name"]
    has_history = not mine.empty
    share = mine.groupby("Category")["Quantity"].sum()
    share = share / share.sum() if has_history else share
    avg_price = float(mine["Unit Price"].mean()) if has_history else 0.0
    sim = _co_purchase(data_version())
    liked = [pid for pid in owned if pid in sim.index]
    popular = sales.groupby("Product ID")["Quantity"].sum()
    popular = popular / popular.max() if not popular.empty else popular

    rows = []
    for p in stocked.itertuples():
        if p.id in owned:
            continue
        pair = sim.loc[liked, p.id] if liked and p.id in sim.columns else pd.Series(dtype=float)
        together = float(pair.max()) if len(pair) else 0.0
        fav = float(share.get(p.category, 0.0))
        deal = deal_for(offers, int(p.id))
        pct = deal["percent"] if deal else 0.0
        fit = 1 - min(abs(p.price - avg_price) / avg_price, 1) if avg_price else 0.0
        pop = float(popular.get(p.id, 0.0))
        score = 3 * together + 3 * fav + 0.5 * fit + 0.6 * pop + (0.7 if p.is_new else 0) + 0.8 * min(pct / 30, 1)
        if together >= 0.2:
            why = f"Often bought together with {names[pair.idxmax()]}"
        elif fav >= 0.25:
            why = f"You shop {p.category} often"
        elif p.is_new:
            why = "New in the shop" + (f", in {p.category} which you like" if fav > 0 else "")
        elif pct:
            why = "On offer for you"
        elif pop >= 0.5:
            why = "A shop favourite"
        else:
            why = "Something different to try"
        rows.append({"product_id": int(p.id), "category": p.category, "score": score, "reason": why})

    rows.sort(key=lambda r: (-r["score"], -r["product_id"]))
    picked, per_category = [], {}
    for r in rows:  # no more than 3 of one category, so the list stays varied
        if per_category.get(r["category"], 0) < 3 and len(picked) < top_n:
            picked.append(r)
            per_category[r["category"]] = per_category.get(r["category"], 0) + 1
    picked += [r for r in rows if r not in picked][:max(0, top_n - len(picked))]
    best = picked[0]["score"] if picked and picked[0]["score"] > 0 else 1
    for r in picked:
        ratio = r["score"] / best
        r["badge"] = ("Great match" if ratio >= 0.75 else "Good match") if has_history and r["score"] > 0 else ""
    return picked


# ------------------------------------------------------------------ analysis

def _recommendations(purchases: pd.DataFrame, products: pd.DataFrame, segments: pd.Series, top_n: int = 5) -> dict:
    """Item-based collaborative filtering, falling back to what is popular for the customer's group."""
    names = products.set_index("id")["name"]
    in_stock = set(products.loc[products["stock"] > 0, "id"])
    basket = (purchases.pivot_table(index="Customer ID", columns="Product ID", values="Quantity",
                                    aggfunc="sum", fill_value=0) > 0).astype(float)
    arr = cosine_similarity(basket.T.values)
    np.fill_diagonal(arr, 0.0)
    sim = pd.DataFrame(arr, index=basket.columns, columns=basket.columns)
    popular = purchases.groupby("Product ID")["Quantity"].sum().sort_values(ascending=False)
    tagged = purchases.assign(seg=purchases["Customer ID"].map(segments))
    by_segment = {s: g.groupby("Product ID")["Quantity"].sum().sort_values(ascending=False)
                  for s, g in tagged.groupby("seg")}
    newest = products.sort_values("id", ascending=False)["id"]
    unsold = pd.Series(1, index=[p for p in newest if p not in popular.index])

    def pick(owned: list, segment: str | None) -> list[dict]:
        rows: list[dict] = []
        if owned:
            score = sim[owned].mean(axis=1).drop(owned, errors="ignore")
            for pid, s in score[score > 0].sort_values(ascending=False).items():
                if pid in in_stock:
                    anchor = sim.loc[pid, owned].idxmax()
                    rows.append({"product_id": int(pid), "match": int(round(s * 100)),
                                 "reason": f"Often bought with {names[anchor]}"})
        seen = set(owned) | {r["product_id"] for r in rows}
        for source, why in ((by_segment.get(segment), "Popular with shoppers like you"),
                            (popular, "A shop favourite"), (unsold, "New in the shop")):
            if source is None:
                continue
            for pid in source.index:
                if len(rows) >= top_n:
                    break
                if pid in in_stock and pid not in seen:
                    rows.append({"product_id": int(pid), "match": None, "reason": why})
                    seen.add(pid)
        return rows[:top_n]

    result = {c: pick([p for p in basket.columns[basket.loc[c] > 0]], segments.get(c)) for c in basket.index}
    result["__new__"] = pick([], None)
    return result


def run_analysis(n_clusters: int = 4) -> dict | None:
    """Segments, RFM, churn and recommendations for every customer with at least one purchase."""
    purchases, products = purchases_df(), products_df()
    if purchases.empty:
        return None
    cols = dict(customer_col="Customer ID", sales_col="Sales", order_col="Order ID", date_col="Order Date")
    cleaned, _ = clean_sales_dataframe(purchases, **cols)
    if cleaned.empty:
        return None
    features, has_dates = build_customer_features(cleaned, **cols)
    customers, _ = segment_customers_kmeans(features, n_clusters=n_clusters, has_valid_dates=has_dates)
    customers = build_insights(customers)
    rfm, _, _ = compute_rfm_analysis(cleaned, **cols)

    customers["Churn_Risk_%"], churn_method, auc = np.nan, "Not available", None
    if has_dates:
        data = pd.DataFrame({"customer": cleaned["Customer ID"], "date": cleaned["Order Date"],
                             "amount": cleaned["Sales"], "order": cleaned["Order ID"]}).dropna()
        if not data.empty:
            scores, auc = predict_churn(data, CHURN_WINDOW_DAYS)
            customers["Churn_Risk_%"] = customers["Customer ID"].map(scores["churn_probability"]).round(1)
            churn_method = "Prediction model" if auc is not None else "Simple rule (not enough history)"
    customers["Member_Tier"] = customers["Segment"].map(TIERS).fillna("Member")
    segments = customers.set_index("Customer ID")["Segment"]
    return {"customers": customers, "rfm": rfm, "recs": _recommendations(purchases, products, segments),
            "churn_method": churn_method, "auc": auc, "products": products}


@st.cache_data(show_spinner="Refreshing the analysis")
def cached_analysis(version: tuple) -> dict | None:
    return run_analysis()


def analysis() -> dict | None:
    return cached_analysis(data_version())


def customer_segment(customer_id: str) -> str | None:
    result = analysis()
    if not result:
        return None
    seg = result["customers"].set_index("Customer ID")["Segment"]
    return seg.get(customer_id)


# ------------------------------------------------------------------ discount analysis

def discount_report(today: date | None = None) -> pd.DataFrame:
    """For each discount: who can use it, how much sold while it ran, and how that compares with before."""
    today_ts = pd.Timestamp(today or date.today())
    discounts, purchases = discounts_df(today), purchases_df()
    result = analysis()
    customers = result["customers"] if result else pd.DataFrame(columns=["Customer ID", "Segment"])
    rows = []
    for d in discounts.itertuples():
        start, end = pd.Timestamp(d.start_date), pd.Timestamp(d.end_date)
        eligible = len(customers) if d.segment == ALL_CUSTOMERS else int((customers["Segment"] == d.segment).sum())
        row = {"ID": d.id, "Product": d.product, "Customer group": d.segment, "Discount %": d.percent,
               "From": d.start_date, "To": d.end_date, "Status": d.status, "Eligible customers": eligible,
               "Units sold in period": None, "Revenue in period": None, "Discounted sales": None,
               "Sales lift %": None}
        if d.status != "Upcoming" and not purchases.empty:
            scope = purchases if pd.isna(d.product_id) else purchases[purchases["Product ID"] == d.product_id]
            when = pd.to_datetime(scope["Order Date"])
            until = min(end, today_ts)
            span = (until - start).days + 1
            during = scope[(when >= start) & (when <= until)]
            before = scope[(when >= start - pd.Timedelta(days=span)) & (when < start)]
            row.update({"Units sold in period": int(during["Quantity"].sum()),
                        "Revenue in period": round(float(during["Sales"].sum()), 2),
                        "Discounted sales": int((during["Discount %"] > 0).sum())})
            if before["Quantity"].sum() > 0 and span > 0:
                row["Sales lift %"] = round((during["Quantity"].sum() / before["Quantity"].sum() - 1) * 100, 1)
        rows.append(row)
    return pd.DataFrame(rows)


def segment_coverage(today: date | None = None) -> pd.DataFrame:
    """How many customers each group has, and how many live offers reach them."""
    result = analysis()
    if not result:
        return pd.DataFrame()
    d = discounts_df(today)
    active = d[d["status"] == "Active"]
    rows = []
    for seg, group in result["customers"].groupby("Segment"):
        offers = active[active["segment"].isin([ALL_CUSTOMERS, seg])]
        rows.append({"Segment": seg, "Customers": len(group), "Revenue": round(float(group["Total_Spend"].sum()), 2),
                     "Avg churn risk %": round(float(group["Churn_Risk_%"].mean()), 1)
                     if group["Churn_Risk_%"].notna().any() else None,
                     "Live offers": len(offers), "Best offer %": float(offers["percent"].max()) if len(offers) else 0.0})
    return pd.DataFrame(rows).sort_values("Revenue", ascending=False).reset_index(drop=True)


# ------------------------------------------------------------------ Excel

def _safe_cell(value):
    # Text that starts with = + - @ would be run as a formula when the file is opened in Excel.
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


def to_excel(sheets: dict[str, pd.DataFrame]) -> bytes:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, df in sheets.items():
            clean = df.copy()
            for col in clean.columns:
                if not pd.api.types.is_numeric_dtype(clean[col]):
                    clean[col] = clean[col].map(_safe_cell)
            clean.to_excel(writer, sheet_name=name[:31], index=False)
            ws = writer.sheets[name[:31]]
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="4B4FA8")
                cell.alignment = Alignment(vertical="center")
            for i, col in enumerate(clean.columns, 1):
                width = max([len(str(col))] + [len(str(v)) for v in clean[col].head(200)]) + 3
                ws.column_dimensions[get_column_letter(i)].width = min(width, 45)
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
    return buffer.getvalue()


def full_workbook() -> bytes:
    """Everything the keeper has entered plus the analysis built from it."""
    sheets = {"Products": products_df().rename(columns={"id": "ID", "name": "Product", "category": "Category",
                                                         "price": "Price", "stock": "Stock"}),
              "Discounts": discounts_df().drop(columns=["product_id"]),
              "Sales": purchases_df().drop(columns=["id", "Product ID"]),
              "Orders": orders_df().drop(columns=["id", "product_id"]).rename(columns={
                  "ref": "Order", "customer_id": "Customer ID", "product": "Product", "quantity": "Qty",
                  "unit_price": "Price", "discount_pct": "Discount %", "amount": "Total", "delivery_option": "Delivery option",
                  "address": "Address", "phone": "Phone", "customer_note": "Customer note", "status": "Status",
                  "delivery_date": "Delivery date", "delivery_method": "Delivery method", "shop_note": "Shop note",
                  "placed_at": "Placed", "updated_at": "Updated"})}
    result = analysis()
    if result:
        keep = ["Customer ID", "Segment", "Persona", "Total_Spend", "Order_Count", "Avg_Order_Value", "Recency_Days",
                "Churn_Risk_%", "Offer", "Channel", "Timing"]
        sheets["Customer Analysis"] = result["customers"][[c for c in keep if c in result["customers"]]]
        sheets["RFM"] = result["rfm"]
        names = result["products"].set_index("id")["name"]
        recs = [{"Customer ID": c, "Rank": i + 1, "Product": names.get(r["product_id"]),
                 "Match %": r["match"], "Why": r["reason"]}
                for c, rows in result["recs"].items() if c != "__new__" for i, r in enumerate(rows)]
        sheets["Recommendations"] = pd.DataFrame(recs)
        sheets["Discount Analysis"] = discount_report()
    return to_excel(sheets)
