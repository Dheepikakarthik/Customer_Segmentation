"""Shop keeper pages: enter products, discounts and sales, create customer logins, export to Excel."""
import html
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

import shop
from analytics import SEGMENT_COLORS
from auth import add_user, list_customers
from views import PURPLES, banner, empty_state, explain, howto, plain, section

AUTO, NONE, CUSTOM = "Best offer this customer qualifies for", "No discount", "Custom %"

# Rules of thumb shown when a group has no live offer.
SUGGESTIONS = {
    "Champions / High-Value": "Reward, don't discount heavily: 5% loyalty perk or early access.",
    "Loyal Customers": "Bundle deals or 8–10% off a second category.",
    "Potential / Mid-Tier": "10% off to nudge them toward a bigger basket.",
    "Promising": "A 10% “come back soon” coupon to win the repeat order.",
    "Need Attention": "10–15% off a product they bought before.",
    "At-Risk / Low Engagement": "A 15–20% win-back offer, time-limited.",
}


def _excel_button(label: str, sheets: dict, file_name: str, key: str) -> None:
    st.download_button(label, lambda: shop.to_excel(sheets), file_name,
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       key=key, icon=":material/download:")


def _flash() -> None:
    """Show the result of the last form submit (set before a rerun)."""
    note = st.session_state.pop("flash", None)
    if note:
        (st.success if note[0] else st.error)(note[1])


def _done(result: tuple[bool, str]) -> None:
    st.session_state["flash"] = result
    st.rerun()


# ------------------------------------------------------------------ Shop Manager

def render_shop_manager() -> None:
    banner("Shop Manager", "Add products, offers and sales. Everything you enter flows into the analysis")
    _flash()
    products = shop.products_df()
    new = shop.new_order_count()
    tabs = st.tabs([f"Orders 🔴 {new} new" if new else "Orders", "Products", "Discounts", "Record a sale", "Customers",
                    "Export to Excel"])
    with tabs[0]:
        _orders_tab()
    with tabs[1]:
        _products_tab(products)
    with tabs[2]:
        _discounts_tab(products)
    with tabs[3]:
        _sales_tab(products)
    with tabs[4]:
        _customers_tab()
    with tabs[5]:
        _export_tab()


# ------------------------------------------------------------------ new-order notifications

def toast_new_orders() -> None:
    """A pop-up the first time each new order is seen in this session, on whichever page the keeper is on."""
    seen = st.session_state.setdefault("toasted_orders", set())
    orders = shop.orders_df()
    fresh = orders[(orders["status"] == "New") & ~orders["id"].isin(seen)]
    for o in fresh.head(3).itertuples():
        st.toast(f"New order {o.ref}: {o.quantity} × {o.product} from {o.customer_id}", icon="🛎️")
    if len(fresh) > 3:
        st.toast(f"…and {len(fresh) - 3} more new orders", icon="🛎️")
    seen.update(int(i) for i in fresh["id"])


def order_alert(open_page=None) -> None:
    """A banner while any order is still waiting for the shop keeper."""
    n = shop.new_order_count()
    if not n:
        return
    with st.container(key="notice"):
        text, button = st.columns([4, 1], vertical_alignment="center")
        text.markdown(f'<div class="notice-text"><span>🔔</span><div><b>{n} new order{"s" if n != 1 else ""} waiting</b>'
                      f'Open Shop Manager, then Orders, to confirm and set the delivery date.</div></div>', unsafe_allow_html=True)
        if open_page:
            button.button("Open orders", key="open_orders", icon=":material/inventory_2:", type="primary",
                          on_click=open_page, width="stretch")


STATUS_COLORS = {"New": "#d9730d", "Confirmed": "#6d3fd0", "Packed": "#6d3fd0", "Out for delivery": "#17776e",
                 "Ready for pickup": "#17776e", "Delivered": "#14825f", "Cancelled": "#c0304f"}


def _orders_tab() -> None:
    explain("Orders from your customers land here, and you get a notification. Confirm each order, choose the delivery date "
            "and how it will be delivered. Customers see every change on their My orders page.", "What is this?")
    orders = shop.orders_df()
    if orders.empty:
        empty_state("No orders yet", "When a customer taps Buy now on a product, the order shows up here.")
        return
    in_progress = orders["status"].isin(shop.OPEN_STATUSES)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("New", int((orders["status"] == "New").sum()), help="Waiting for you to confirm.")
    m2.metric("In progress", int(in_progress.sum()), help="Confirmed, packed, out for delivery or ready for pickup.")
    m3.metric("Delivered", int((orders["status"] == "Delivered").sum()))
    m4.metric("Cancelled", int((orders["status"] == "Cancelled").sum()))

    views = {"Needs action": orders["status"] == "New", "In progress": in_progress,
             "Delivered": orders["status"] == "Delivered", "Cancelled": orders["status"] == "Cancelled",
             "All orders": orders["status"].notna()}
    st.session_state.setdefault("order_filter", "Needs action" if views["Needs action"].any() else "All orders")
    c1, c2 = st.columns([2, 1.4], vertical_alignment="bottom")
    choice = c1.segmented_control("Show", list(views), key="order_filter") or "All orders"
    find = c2.text_input("Find an order", placeholder="Order number or customer ID").strip().lower()
    shown = orders[views[choice]]
    if find:
        shown = shown[shown["ref"].str.lower().str.contains(find, regex=False)
                      | shown["customer_id"].str.lower().str.contains(find, regex=False)]
    if shown.empty:
        st.info("No orders here.")
    for o in shown.head(30).itertuples():
        with st.expander(f"{o.ref}  ·  {o.product} × {o.quantity}  ·  {o.customer_id}  ·  {o.status}", expanded=o.status == "New"):
            pic, info = st.columns([1, 2.6])
            image = shop.product_image(o.product_id)
            if image:
                pic.image(image, width="stretch")
            home = o.delivery_option == shop.DELIVERY_OPTIONS[0]
            lines = [f"<b>Customer:</b> {html.escape(o.customer_id)} · {html.escape(o.phone)}",
                     f"<b>Total:</b> ₹{o.amount:,.2f}" + (f" ({o.discount_pct:g}% discount applied)" if o.discount_pct else ""),
                     f"<b>Wants:</b> {html.escape(o.delivery_option)}",
                     f"<b>Placed:</b> {html.escape(str(o.placed_at)[:16])}"]
            if home:
                lines.insert(3, f"<b>Address:</b> {html.escape(o.address)}")
            if o.customer_note:
                lines.append(f"<b>Customer note:</b> {html.escape(o.customer_note)}")
            info.markdown(f'<span class="status" style="background:{STATUS_COLORS.get(o.status, "#6d3fd0")}">{o.status}</span>'
                          f'<div class="order-lines">{"<br>".join(lines)}</div>', unsafe_allow_html=True)
            if o.status in ("Delivered", "Cancelled"):
                st.caption("This order is finished, so it can no longer be changed.")
                continue
            choices = [x for x in shop.ORDER_STATUSES if x != ("Ready for pickup" if home else "Out for delivery")]
            methods = shop.DELIVERY_METHODS[o.delivery_option]
            soon = date.today() + timedelta(days=2 if home else 1)
            with st.form(f"order_form_{o.id}"):
                f1, f2, f3 = st.columns(3)
                status = f1.selectbox("Status", choices, index=choices.index("Confirmed" if o.status == "New" else o.status))
                when = f2.date_input("Delivery date" if home else "Pickup date",
                                     value=date.fromisoformat(o.delivery_date) if o.delivery_date else soon)
                method = f3.selectbox("Delivery method" if home else "Pickup", methods,
                                      index=methods.index(o.delivery_method) if o.delivery_method in methods else 0)
                message = st.text_input("Message to the customer (optional)", value=o.shop_note,
                                        placeholder="e.g. Courier tracking number, or what time to collect")
                if st.form_submit_button("Update order", type="primary", icon=":material/check:"):
                    _done(shop.update_order(o.id, status, when, method, message))
    if len(shown) > 30:
        st.caption(f"Showing the latest 30 of {len(shown)} orders. Use the search box to find an older one.")
    _excel_button("Download orders (Excel)", {"Orders": orders.drop(columns=["id", "product_id"])}, "orders.xlsx", "x_orders")


def _products_tab(products: pd.DataFrame) -> None:
    explain("Your catalogue. Add each item once. Customers see it on their Shop tab straight away (items with 0 stock show as out of stock). Edit price or stock in the table.", "What is this?")
    st.markdown("##### Add a product")
    with st.form("add_product", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns([2, 1.4, 1, 1])
        name = c1.text_input("Product name", placeholder="e.g. Wireless earbuds")
        category = c2.text_input("Category", placeholder="e.g. Electronics")
        price = c3.number_input("Price", min_value=0.0, step=10.0, format="%.2f")
        stock = c4.number_input("Stock", min_value=0, step=1)
        photo = st.file_uploader("Product photo (optional, JPG, PNG or WEBP)", type=["jpg", "jpeg", "png", "webp"],
                                 help="Customers see this photo on the product. You can add or change it later.")
        if st.form_submit_button("Add product", type="primary", icon=":material/add:"):
            _done(shop.add_product(name, category, price, int(stock), photo.getvalue() if photo else None))

    st.markdown("##### Your catalogue")
    if products.empty:
        empty_state("No products yet", "Add your first one using the form above.")
        return
    st.caption("Click a category, price or stock cell to edit it, then press Save changes.")
    with st.form("edit_products"):
        edited = st.data_editor(
            products, hide_index=True, width="stretch", disabled=["id", "name"], key="product_editor",
            column_config={"id": None, "name": "Product", "category": "Category",
                           "price": st.column_config.NumberColumn("Price", min_value=0.01, format="%.2f"),
                           "stock": st.column_config.NumberColumn("Stock", min_value=0, step=1)})
        if st.form_submit_button("Save changes", icon=":material/save:"):
            changed = edited[(edited != products).any(axis=1)]
            for row in changed.itertuples():
                shop.update_product(row.id, row.category, row.price, row.stock)
            _done((True, f"Updated {len(changed)} product(s)." if len(changed) else "No changes to save."))
    _photo_manager(products)
    low = products[products["stock"] <= 5]
    if not low.empty:
        st.warning("Running low: " + ", ".join(f"{r.name} ({r.stock})" for r in low.itertuples()))
    _excel_button("Download products (Excel)", {"Products": products.drop(columns="id")}, "products.xlsx", "x_products")


def _photo_manager(products: pd.DataFrame) -> None:
    st.markdown("##### Product photos")
    st.caption("Customers can see and order a product much more easily when it has a clear photo.")
    have = shop.catalogue_df().set_index("id")["has_image"]
    missing = [r.name for r in products.itertuples() if not have.get(r.id, False)]
    if missing:
        st.warning("No photo yet: " + ", ".join(missing))
    with st.form("photo_form", clear_on_submit=True):
        c1, c2 = st.columns([1, 1.4])
        pid = c1.selectbox("Product", products["id"], format_func=lambda i: products.set_index("id").at[i, "name"])
        file = c2.file_uploader("New photo", type=["jpg", "jpeg", "png", "webp"])
        b1, b2 = st.columns(2)
        save = b1.form_submit_button("Save photo", type="primary", icon=":material/upload:")
        remove = b2.form_submit_button("Remove photo", icon=":material/delete:")
        if save:
            _done(shop.set_product_image(int(pid), file.getvalue()) if file else (False, "Please choose a photo first."))
        if remove:
            shop.clear_product_image(int(pid))
            _done((True, "Photo removed."))
    with_photo = products[products["id"].map(lambda i: bool(have.get(i, False)))]
    if not with_photo.empty:
        for start in range(0, len(with_photo), 6):
            for col, r in zip(st.columns(6), with_photo.iloc[start:start + 6].itertuples()):
                col.image(shop.product_image(r.id), caption=r.name, width="stretch")


def _discounts_tab(products: pd.DataFrame) -> None:
    explain("Make an offer on one product or on everything, for one customer group or for everyone. While it runs, the customers it applies to see it highlighted on their page.", "What is this?")
    st.markdown("##### Create a discount")
    st.caption("Aim an offer at one customer group, or at everyone. Groups come from the customer segmentation.")
    choices = {"All products": None, **{r.name: int(r.id) for r in products.itertuples()}}
    with st.form("add_discount", clear_on_submit=True):
        c1, c2, c3 = st.columns([1.6, 1.6, 1])
        target = c1.selectbox("Applies to", list(choices))
        group = c2.selectbox("Customer group", shop.SEGMENTS)
        percent = c3.number_input("Discount %", min_value=1.0, max_value=90.0, value=10.0, step=1.0)
        d1, d2, d3 = st.columns([1, 1, 2])
        start = d1.date_input("Starts", value=date.today())
        end = d2.date_input("Ends", value=date.today() + timedelta(days=14))
        note = d3.text_input("Note (optional)", placeholder="e.g. Diwali win-back offer")
        if st.form_submit_button("Save discount", type="primary", icon=":material/sell:"):
            _done(shop.add_discount(choices[target], group, percent, start, end, note))

    discounts = shop.discounts_df()
    st.markdown("##### All discounts")
    if discounts.empty:
        empty_state("No discounts yet", "Create your first offer above.")
        return
    show = discounts.drop(columns=["product_id", "price"]).rename(columns={
        "id": "ID", "product": "Product", "segment": "Customer group", "percent": "Discount %",
        "start_date": "From", "end_date": "To", "note": "Note", "status": "Status"})
    st.dataframe(show, width="stretch", hide_index=True)
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    pick = c1.selectbox("Remove a discount", discounts["id"], index=None, placeholder="Choose a discount ID",
                        format_func=lambda i: f"#{i}: {discounts.set_index('id').at[i, 'product']} "
                                              f"({discounts.set_index('id').at[i, 'percent']:g}% for "
                                              f"{discounts.set_index('id').at[i, 'segment']})")
    if c2.button("Remove", disabled=pick is None, width="stretch", icon=":material/delete:"):
        shop.delete_discount(pick)
        _done((True, "Discount removed."))
    _excel_button("Download discounts (Excel)", {"Discounts": show}, "discounts.xlsx", "x_discounts")


def _sales_tab(products: pd.DataFrame) -> None:
    explain("Record each sale here. It lowers stock, appears in the customer's purchases and sharpens the products we recommend to them.", "What is this?")
    st.markdown("##### Record a sale")
    if products.empty:
        st.info("Add at least one product first.")
        return
    registered = [u for u, _ in list_customers()]
    labels = {r.id: f"{r.name}  (₹{r.price:,.2f}, {r.stock} in stock)" for r in products.itertuples()}
    with st.form("add_sale", clear_on_submit=True):
        c1, c2 = st.columns(2)
        known = c1.selectbox("Registered customer", registered, index=None, placeholder="Choose a customer")
        typed = c2.text_input("Or type a customer ID", placeholder="For customers without a login")
        c3, c4, c5 = st.columns([2.2, 1, 1.2])
        pid = c3.selectbox("Product", list(labels), format_func=labels.get)
        qty = c4.number_input("Quantity", min_value=1, value=1, step=1)
        when = c5.date_input("Date", value=date.today())
        c6, c7, c8 = st.columns([2, 1, 1.6])
        mode = c6.selectbox("Discount", [AUTO, NONE, CUSTOM])
        custom = c7.number_input("Custom %", min_value=0.0, max_value=90.0, value=0.0, step=1.0)
        order = c8.text_input("Order ID (optional)", placeholder="Blank = new order")
        if st.form_submit_button("Record sale", type="primary", icon=":material/point_of_sale:"):
            customer = (typed or known or "").strip()
            pct = 0.0
            if mode == AUTO and customer:
                pct = shop.best_discount_pct(int(pid), shop.customer_segment(customer))
            elif mode == CUSTOM:
                pct = custom
            _done(shop.record_sale(customer, int(pid), int(qty), pct, when, order))

    st.markdown("##### Recent sales")
    sales = shop.purchases_df()
    if sales.empty:
        empty_state("No sales recorded yet", "Record your first sale above and it will show up here.")
        return
    st.dataframe(sales.drop(columns=["id", "Product ID"]).head(50), width="stretch", hide_index=True)
    st.caption(f"Showing the latest 50 of {len(sales):,} sales. The Excel file has all of them.")
    _excel_button("Download all sales (Excel)", {"Sales": sales.drop(columns=["id", "Product ID"])},
                  "sales.xlsx", "x_sales")


def _customers_tab() -> None:
    explain("Give a customer a login so they can see their own purchases, offers and recommended products.", "What is this?")
    st.markdown("##### Give a customer a login")
    st.caption("New shoppers can sign up themselves. Use this for customers who are already in your sales records, "
               "so they can see their own history. Share the temporary password with them in person.")
    spent = shop.customers_with_purchases()
    with st.form("add_customer", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        username = c1.text_input("Customer ID (their username)", placeholder="e.g. CUST-001")
        full = c2.text_input("Full name (optional)")
        password = c3.text_input("Temporary password", type="password")
        if st.form_submit_button("Create login", type="primary", icon=":material/person_add:"):
            _done(add_user(username, password, "customer", full))
    rows = list_customers()
    st.markdown("##### Registered customers")
    if rows:
        table = pd.DataFrame(rows, columns=["Customer ID", "Name"])
        table["Has purchases"] = table["Customer ID"].isin(spent).map({True: "Yes", False: "Not yet"})
        st.dataframe(table, width="stretch", hide_index=True)
    else:
        st.info("No customer logins yet.")
    loose = sorted(spent - {u for u, _ in rows})
    if loose:
        st.caption(f"{len(loose)} customer ID(s) in your sales have no login yet: " + ", ".join(loose))


def _export_tab() -> None:
    explain("One Excel file with all your products, sales and analysis, ready to share or keep.", "What is this?")
    st.markdown("##### One Excel workbook with everything")
    st.write("Sheets: **Products, Discounts, Sales, Customer Analysis (segments and churn risk), RFM, "
             "Recommendations and Discount Analysis.** It is rebuilt from your latest entries each time you download.")
    st.download_button("Download full workbook", shop.full_workbook, "shop_workbook.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       type="primary", icon=":material/table_view:", key="x_full")


# ------------------------------------------------------------------ Discount Analysis

def render_discount_analysis(style, currency: str = "₹") -> None:
    banner("Discount Analysis", "Which groups your offers reach, and whether they are working")
    report = shop.discount_report()
    coverage = shop.segment_coverage()
    if report.empty:
        st.info("You have not created any discounts yet. Add one in Shop Manager > Discounts and the analysis appears here.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Active offers", int((report["Status"] == "Active").sum()))
        m2.metric("Upcoming", int((report["Status"] == "Upcoming").sum()))
        m3.metric("Expired", int((report["Status"] == "Expired").sum()))
        m4.metric("Average discount", f"{report['Discount %'].mean():.0f}%")

    if coverage.empty:
        st.info("Record some sales to see how your customer groups line up with your offers.")
    else:
        section("Do your offers reach every group?")
        howto("Left: how many customers are in each group. The label on each bar says how many live offers reach that group, and a "
              "group with 0 offers is missing out. Right: how likely each group is to stop buying.")
        left, right = st.columns(2)
        fig = px.bar(coverage, x="Segment", y="Customers", color="Segment", color_discrete_map=SEGMENT_COLORS,
                     text="Live offers", title="Customers per group (label = live offers reaching them)")
        fig.update_traces(texttemplate="%{text} offer(s)", textposition="outside")
        left.plotly_chart(style(fig), width="stretch")
        risk = coverage.dropna(subset=["Avg churn risk %"])
        if not risk.empty:
            fig = px.bar(risk, x="Segment", y="Avg churn risk %", color="Segment", color_discrete_map=SEGMENT_COLORS,
                         title="Average churn risk per group")
            right.plotly_chart(style(fig), width="stretch")
        gaps = coverage[coverage["Live offers"] == 0]
        for r in gaps.itertuples():
            st.warning(f"**{r.Segment}** ({r.Customers} customers, {currency}{r.Revenue:,.0f} spent) has no live offer. "
                       + SUGGESTIONS.get(r.Segment, ""))
        st.dataframe(coverage, width="stretch", hide_index=True)

    if not report.empty:
        section("How each discount performed")
        st.caption("Sales lift compares units sold while the discount ran with the same number of days before it. "
                   "It needs sales history before the start date, and other factors (season, stock) also move sales.")
        measured = report.dropna(subset=["Sales lift %"])
        if not measured.empty:
            howto("Each bar shows how much more (or less) of the product sold while the offer ran, compared with the same number of days "
                  "before it. A taller bar means the offer worked better.")
            labels = measured["Product"] + " (" + measured["Discount %"].map("{:g}%".format) + ", #" \
                + measured["ID"].astype(str) + ")"
            fig = px.bar(measured.assign(Discount=labels), x="Discount", y="Sales lift %", color="Sales lift %",
                         color_continuous_scale=PURPLES, title="Sales lift while the discount ran")
            st.plotly_chart(style(fig), width="stretch")
        st.dataframe(report, width="stretch", hide_index=True)
        _excel_button("Download discount analysis (Excel)", {"Discount Analysis": report, "Segment Coverage": coverage},
                      "discount_analysis.xlsx", "x_disc_analysis")
