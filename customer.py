"""Customer portal: browse the shop, picks chosen for me, my offers and my purchases.

Every live discount is highlighted: an offers banner at the top, a pop-up when a new offer appears,
and an orange SALE ribbon on each discounted product.
"""
import html

import pandas as pd
import plotly.express as px
import streamlit as st

import shop
from views import art, empty_state, explain, money, sidebar_footer, sidebar_header

PORTAL_CSS = """
<style>
.hello{position:relative;padding:28px 34px;border:1px solid #e3d8fa;border-radius:26px;margin-bottom:18px;overflow:hidden;
 background:linear-gradient(110deg,#f2eaff,#e3d4fb 60%,#d4bff8)}
.hello h1{margin:0 0 4px;font-size:clamp(24px,3vw,36px);font-weight:800}.hello p{margin:0;color:#443e73;font-size:16px;max-width:560px}
.hello .art{position:absolute;right:26px;top:50%;transform:translateY(-50%);height:140px;width:auto}
@media(max-width:800px){.hello .art{display:none}}
.tier{display:inline-block;margin-top:14px;padding:5px 16px;border-radius:99px;font-weight:700;font-size:14px;color:#fff;
 background:linear-gradient(90deg,#4d2aa8,#7c4dd8);box-shadow:0 8px 18px #4d2aa844}
.deals{padding:16px 20px;margin-bottom:16px;border-radius:20px;border:1px solid #f3b472;
 background:linear-gradient(110deg,#fff3e1,#ffe6d3);animation:glow 2.8s ease-in-out infinite}
@keyframes glow{50%{box-shadow:0 0 24px #f3b47277}}
.deals h3{margin:0 0 6px;font-size:19px}
.chip{display:inline-block;margin:6px 8px 0 0;padding:6px 13px;border-radius:99px;background:#fff;border:1px solid #f3b472;font-size:14px;color:#1d1456}
.chip b{color:#d9730d}.chip i{color:#4a447a;font-style:normal;margin-left:6px;font-size:12px}
.pcard{position:relative;padding-bottom:8px}
.pcard h4{margin:0 0 2px;font-size:17px;padding-right:70px}
.pcard .cat{color:#4a447a;font-size:13px;margin-bottom:8px}
.price{font-size:21px;font-weight:800;color:#1d1456}.was{color:#6f6a96;text-decoration:line-through;margin-left:8px;font-size:14px}
.ribbon{position:absolute;top:-6px;right:-6px;padding:4px 12px;border-radius:0 10px 0 12px;font-weight:800;
 font-size:13px;color:#fff;background:linear-gradient(90deg,#f0a35e,#e5776f)}
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .pcard.sale),
[data-testid="stVerticalBlockBorderWrapper"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] .pcard.sale){
 border:1px solid #f3b472!important;box-shadow:0 8px 24px #f3b47244;background:linear-gradient(160deg,#fff6ea,#fff)}
.pcard.out{opacity:.55}
.tag{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:700;margin:0 6px 6px 0;background:#6d3fd0;color:#fff}
.tag.low{background:#fde6ea;color:#c0304f;border:1px solid #f1b5c0}.tag.out{background:#efeaf9;color:#4a447a}
.tag.match{background:#d9f5f2;color:#17776e}
.save{color:#17776e;font-size:13px;font-weight:700;margin-top:4px}
.why{color:#17776e;font-size:13px;margin-top:6px}.fine{color:#4a447a;font-size:13px}
</style>
"""


def _style(fig):
    fig.update_layout(template="plotly_white", colorway=["#7c4dd8", "#6fcfc8", "#f8c98e", "#b9a2f2", "#8fb7f0"],
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#1d1456"),
                      margin=dict(l=10, r=10, t=50, b=10))
    return fig


def _price(value: float) -> str:
    return f"₹{value:,.0f}" if abs(value - round(value)) < 1e-9 else f"₹{value:,.2f}"


@st.dialog("Place your order")
def _order_dialog(pid: int, name: str, price: float, stock: int, percent: float) -> None:
    """Quantity, how to receive it, where to send it. The shop keeper is told as soon as it is placed."""
    left, right = st.columns([1, 1.6], vertical_alignment="center")
    image = shop.product_image(pid)
    if image:
        left.image(image, width="stretch")
    unit = price * (1 - percent / 100)
    right.markdown(f"**{html.escape(name)}**")
    right.markdown(f"{_price(unit)}" + (f" ~~{_price(price)}~~ ({percent:g}% off)" if percent else "") + " each")
    qty = st.number_input("Quantity", 1, max(1, min(stock, 20)), 1, key=f"q_{pid}")
    option = st.radio("How would you like to get it?", shop.DELIVERY_OPTIONS, horizontal=True, key=f"o_{pid}")
    address = ""
    if option == shop.DELIVERY_OPTIONS[0]:
        address = st.text_area("Delivery address", value=st.session_state.get("saved_address", ""), key=f"a_{pid}", height=90,
                               placeholder="House number, street, area, city and PIN code")
    phone = st.text_input("Phone number", value=st.session_state.get("saved_phone", ""), key=f"p_{pid}",
                          placeholder="So the shop can reach you")
    note = st.text_input("Note for the shop (optional)", key=f"n_{pid}", placeholder="e.g. Please call before delivery")
    st.markdown(f"#### Total: {_price(unit * qty)}")
    st.caption("You pay when you receive it. The shop will confirm your order and tell you the delivery date.")
    if st.button("Place order", type="primary", width="stretch", key=f"place_{pid}", icon=":material/shopping_bag:"):
        ok, message = shop.place_order(st.session_state["username"], pid, int(qty), option, address, phone, note)
        if ok:
            st.session_state.update(order_flash=message, saved_phone=phone, saved_address=address)
            st.rerun()
        st.error(message)


def _product_card(p, deal: dict | None = None, reason: str = "", badge: str = "", ctx: str = "shop") -> None:
    """One product with its photo. A live discount gives it an orange border, a SALE ribbon and the saving."""
    stock, price = int(p.stock), float(p.price)
    css = "pcard" + (" sale" if deal else "") + (" out" if stock <= 0 else "")
    with st.container(border=True):
        photo = shop.product_image(int(p.id)) if getattr(p, "has_image", True) else None
        if photo:
            st.image(photo, width="stretch")
        else:
            st.markdown('<div class="pimg">🛍️</div>', unsafe_allow_html=True)
        tags = ""
        if p.is_new:
            tags += '<span class="tag">NEW</span>'
        if badge:
            tags += f'<span class="tag match">{html.escape(badge)}</span>'
        if stock <= 0:
            tags += '<span class="tag out">Out of stock</span>'
        elif stock <= 5:
            tags += f'<span class="tag low">Only {stock} left</span>'
        ribbon = f'<span class="ribbon">{deal["percent"]:g}% OFF</span>' if deal else ""
        if deal:
            now = price * (1 - deal["percent"] / 100)
            money_line = (f'<span class="price">{_price(now)}</span><span class="was">{_price(price)}</span>'
                          f'<div class="save">You save {_price(price - now)} · offer ends {html.escape(deal["ends"])}</div>')
            if deal["note"]:
                money_line += f'<div class="fine">{html.escape(deal["note"])}</div>'
        else:
            money_line = f'<span class="price">{_price(price)}</span>'
        why = f'<div class="why">{html.escape(reason)}</div>' if reason else ""
        st.markdown(f'<div class="{css}">{ribbon}<h4>{html.escape(str(p.name))}</h4>'
                    f'<div class="cat">{html.escape(str(p.category))}</div>{tags}<br>{money_line}{why}</div>',
                    unsafe_allow_html=True)
        if st.button("Out of stock" if stock <= 0 else "Buy now", key=f"buy_{ctx}_{int(p.id)}", type="primary",
                     icon=":material/shopping_bag:", disabled=stock <= 0, width="stretch"):
            _order_dialog(int(p.id), str(p.name), price, stock, deal["percent"] if deal else 0.0)


def _day(value) -> str:
    return pd.to_datetime(value).strftime("%a, %d %b %Y")


def _order_html(o) -> str:
    home = o.delivery_option == shop.DELIVERY_OPTIONS[0]
    color = {"New": "#d9730d", "Delivered": "#14825f", "Cancelled": "#c0304f"}.get(o.status, "#6d3fd0")
    head = (f'<div class="order-title">{html.escape(str(o.product))} × {o.quantity}</div>'
            f'<div class="fine">Order {html.escape(o.ref)} · placed {html.escape(str(o.placed_at)[:10])} · {_price(o.amount)}</div>'
            f'<span class="status" style="background:{color}">{html.escape(o.status)}</span>')
    if o.status == "Cancelled":
        steps = ""
    else:
        names = ["Placed", "Confirmed", "Packed", "Out for delivery" if home else "Ready for pickup", "Delivered"]
        at = {"New": 0, "Confirmed": 1, "Packed": 2, "Out for delivery": 3, "Ready for pickup": 3, "Delivered": 4}[o.status]
        steps = '<div class="steps">' + "".join(
            f'<span class="{"done" if i < at else "now" if i == at else ""}">{n}</span>' for i, n in enumerate(names)) + "</div>"
    if o.status == "Delivered":
        when = f"Delivered on {_day(o.delivery_date)}" if o.delivery_date else "Delivered"
    elif o.delivery_date and o.status != "Cancelled":
        when = f"{'Delivery' if home else 'Pickup'} date: <b>{_day(o.delivery_date)}</b>" + (
            f" · {html.escape(o.delivery_method)}" if o.delivery_method else "")
    elif o.status == "New":
        when = "Waiting for the shop to confirm and set your delivery date."
    else:
        when = ""
    note = f'<div class="why">Message from the shop: {html.escape(o.shop_note)}</div>' if o.shop_note else ""
    return head + steps + (f'<div class="save">{when}</div>' if when else "") + note


def _order_updates(orders: pd.DataFrame) -> None:
    """A pop-up once per session for each order the shop has moved along."""
    told = st.session_state.setdefault("order_updates_seen", set())
    for o in orders[orders["status"].isin(shop.OPEN_STATUSES)].head(3).itertuples():
        if (o.id, o.status) not in told:
            when = f" Date: {_day(o.delivery_date)}." if o.delivery_date else ""
            st.toast(f"Order {o.ref} is {o.status.lower()}.{when}", icon="📦")
            told.add((o.id, o.status))


def _grid(items, render, columns: int = 3) -> None:
    for start in range(0, len(items), columns):
        for col, item in zip(st.columns(columns), items[start:start + columns]):
            with col:
                render(item)


def _offers_banner(offers: pd.DataFrame, names: dict) -> None:
    """Always at the top while an offer is live, and a pop-up the first time each offer appears."""
    if offers.empty:
        return
    chips = ""
    for o in offers.sort_values("percent", ascending=False).itertuples():
        target = "everything in the shop" if pd.isna(o.product_id) else names.get(int(o.product_id), o.product)
        chips += (f'<span class="chip"><b>{o.percent:g}% OFF</b> {html.escape(str(target))}'
                  f'<i>until {html.escape(o.end_date)}</i></span>')
    count = len(offers)
    st.markdown(f'<div class="deals"><h3>🔥 {count} offer{"s" if count != 1 else ""} for you right now</h3>{chips}</div>',
                unsafe_allow_html=True)
    seen = st.session_state.setdefault("seen_offers", set())
    fresh = [int(i) for i in offers["id"] if int(i) not in seen]
    if fresh:
        best = offers[offers["id"].isin(fresh)]["percent"].max()
        st.toast(f"New offer for you: up to {best:g}% off!", icon="🎉")
        seen.update(fresh)


def render_customer_portal(user: dict) -> None:
    username, name = user["username"], user["name"]
    st.markdown(PORTAL_CSS, unsafe_allow_html=True)
    sidebar_header(name, "Customer")
    st.sidebar.caption("This page shows only your own purchases and offers.")
    if st.sidebar.button("Logout", icon=":material/logout:", width="stretch", key="logout"):
        st.session_state.update(logged_in=False, username="", role="", name="", seen_offers=set())
        st.rerun()
    sidebar_footer()

    mine = shop.customer_purchases(username)
    try:
        result = shop.analysis()
    except Exception:  # the portal must keep working even if the shop's analysis cannot run yet
        result = None
    segment = None
    if result is not None and username in set(result["customers"]["Customer ID"]):
        segment = result["customers"].set_index("Customer ID").loc[username, "Segment"]
    tier = shop.TIERS.get(segment, "New Member")

    products = shop.catalogue_df()
    names = products.set_index("id")["name"].to_dict()
    offers = shop.offers_for(segment)

    greeting = "Welcome back" if not mine.empty else "Welcome"
    st.markdown(f'<div class="hello"><h1>{greeting}, {html.escape(name)}</h1>'
                f'<p>Browse the shop, see products picked for you, and never miss an offer.</p>'
                f'<span class="tier">{html.escape(tier)}</span>{art("tag").replace("<svg ", "<svg class=art ", 1)}</div>',
                unsafe_allow_html=True)
    _offers_banner(offers, names)
    flash = st.session_state.pop("order_flash", None)
    if flash:
        st.success(flash)
        st.toast("Your order was sent to the shop.", icon="🛍️")
    my_orders = shop.customer_orders(username)
    _order_updates(my_orders)

    if not mine.empty:
        saved = float((mine["Price"] * mine["Qty"] - mine["Paid"]).sum())
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Orders", mine["Order"].nunique(), help="How many separate orders you have placed.")
        m2.metric("Items bought", int(mine["Qty"].sum()), help="Total number of items across all your orders.")
        m3.metric("Total spent", money(mine["Paid"].sum()), help=f"Exact amount: ₹{mine['Paid'].sum():,.2f}")
        m4.metric("Saved with discounts", money(saved), help="What you did not pay thanks to discounts.")

    active = int(my_orders["status"].isin(["New"] + shop.OPEN_STATUSES).sum())
    shop_tab, picks_tab, offers_tab, orders_tab, purchases_tab = st.tabs(
        ["Shop", "Recommended for you", f"My offers ({len(offers)})" if len(offers) else "My offers",
         f"My orders ({active})" if active else "My orders", "My purchases"])

    with shop_tab:
        explain("Everything the shop sells. Products with an offer for you are highlighted in orange.")
        if products.empty:
            empty_state("The shop is being stocked", "The shop has not added any products yet. Please check back soon.")
        else:
            c1, c2, c3 = st.columns([2, 1.3, 1], vertical_alignment="bottom")
            query = c1.text_input("Search products", placeholder="Search products", label_visibility="collapsed")
            category = c2.selectbox("Category", ["All categories"] + sorted(products["category"].unique()),
                                    label_visibility="collapsed")
            only_offers = c3.toggle("Offers only")
            view = products
            if query.strip():
                view = view[view["name"].str.contains(query.strip(), case=False, regex=False)]
            if category != "All categories":
                view = view[view["category"] == category]
            deals = {int(i): shop.deal_for(offers, int(i)) for i in view["id"]}
            if only_offers:
                view = view[view["id"].map(lambda i: deals[int(i)] is not None)]
            # offers first, then in-stock, then A to Z
            view = view.assign(_o=view["id"].map(lambda i: deals[int(i)] is None),
                               _s=view["stock"] <= 0).sort_values(["_o", "_s", "name"])
            if view.empty:
                empty_state("No products match", "Try a different search or category.")
            else:
                st.caption(f"{len(view)} product{'s' if len(view) != 1 else ''}. "
                           "Tap Buy now on any product to order it.")
                _grid(list(view.itertuples()), lambda p: _product_card(p, deals[int(p.id)], ctx="shop"))

    with picks_tab:
        explain("Chosen from what you have bought: the categories you shop most, products that other customers buy "
                "together with yours, and new arrivals. Offers move products higher up."
                if not mine.empty else
                "You have no purchases yet, so we show popular and new products. After your first purchase these "
                "will be picked just for you.")
        picks = shop.recommendations_for(username, segment)
        if not picks:
            empty_state("Nothing to suggest yet", "Please check back soon.")
        else:
            by_id = {int(p.id): p for p in products.itertuples()}

            def show(pick):
                _product_card(by_id[pick["product_id"]], shop.deal_for(offers, pick["product_id"]),
                              pick["reason"], pick["badge"], ctx="picks")
            _grid(picks, show)

    with offers_tab:
        explain("Discounts you can use right now. Each one is also marked on the product in the Shop tab.")
        upcoming = shop.discounts_df()
        upcoming = upcoming[(upcoming["status"] == "Upcoming")
                            & upcoming["segment"].isin([shop.ALL_CUSTOMERS] + ([segment] if segment else []))]
        if offers.empty:
            empty_state("No offers right now", "New ones will be highlighted here and at the top of the page.")
        else:
            by_id = {int(p.id): p for p in products.itertuples()}
            for o in offers[offers["product_id"].isna()].itertuples():
                with st.container(border=True):
                    st.markdown(f'<div class="pcard sale"><span class="ribbon">{o.percent:g}% OFF</span>'
                                f'<h4>{o.percent:g}% off everything</h4><div class="cat">Storewide offer</div>'
                                f'<div class="fine">{html.escape(o.note or "")}</div>'
                                f'<div class="save">Offer ends {html.escape(o.end_date)}</div></div>',
                                unsafe_allow_html=True)
            single = offers[offers["product_id"].notna()]
            _grid([by_id[int(i)] for i in single["product_id"].unique() if int(i) in by_id],
                  lambda p: _product_card(p, shop.deal_for(offers, int(p.id)), ctx="offers"))
        if not upcoming.empty:
            st.markdown("##### Coming soon")
            for o in upcoming.itertuples():
                st.write(f"🗓️ {o.percent:g}% off {o.product}, starting {o.start_date}")

    with orders_tab:
        explain("Your orders and where they are. The shop sets the delivery date, and you can follow each order until it arrives.")
        if my_orders.empty:
            empty_state("No orders yet", "Tap Buy now on any product in the Shop tab to place your first order.")
        for o in my_orders.itertuples():
            with st.container(border=True):
                pic, info = st.columns([1, 3])
                photo = shop.product_image(int(o.product_id))
                if photo:
                    pic.image(photo, width="stretch")
                info.markdown(_order_html(o), unsafe_allow_html=True)
                if o.status == "New":
                    if info.button("Cancel this order", key=f"cancel_{o.id}", icon=":material/close:"):
                        ok, message = shop.cancel_my_order(int(o.id), username)
                        st.session_state["order_flash"] = message
                        st.rerun()

    with purchases_tab:
        explain("Everything you have bought, and where your money goes.")
        if mine.empty:
            empty_state("No purchases yet", "Once you shop with us, they will show up here.")
        else:
            fav = mine.groupby("Category")["Qty"].sum()
            st.success(f"You shop **{fav.idxmax()}** the most: {fav.max() / fav.sum():.0%} of everything you buy. "
                       f"Your last purchase was on {mine['Date'].max()}.")
            left, right = st.columns([1.6, 1])
            with right:
                by_cat = mine.groupby("Category", as_index=False)["Paid"].sum()
                fig = px.pie(by_cat, names="Category", values="Paid", hole=0.5, title="Where your money goes")
                fig.update_traces(textinfo="percent+label")
                st.plotly_chart(_style(fig), width="stretch")
            with left:
                st.dataframe(mine.drop(columns="product_id"), width="stretch", hide_index=True, column_config={
                    "Price": st.column_config.NumberColumn(format="₹%.2f"),
                    "Paid": st.column_config.NumberColumn(format="₹%.2f"),
                    "Discount %": st.column_config.NumberColumn(format="%g%%")})
