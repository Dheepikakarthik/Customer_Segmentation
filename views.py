"""Light lavender theme pieces: sidebar identity, page banners, KPI cards, illustrations and the welcome screen."""
import base64
import html
import re as _re

import streamlit as st
import streamlit.components.v1 as components

from ui import inject_theme

PURPLES = ["#efe7fd", "#b9a2f2", "#7c4dd8"]

CSS = """
<style>
.side-logo{padding:4px 4px 14px}
.side-logo svg{width:64px;height:56px;display:block}
.side-name{font-weight:800;font-size:25px;line-height:1.12;color:#1d1456;margin-top:2px}
.side-tag{font-size:11.5px;color:#4a447a;margin-top:8px}
.side-foot{margin-top:26px;padding:14px 16px;border-radius:16px;background:#ffffffb3;border:1px solid #ffffff;text-align:center;
 box-shadow:0 8px 20px #6d3fd01a}
.side-foot b{display:block;font-size:13px;color:#1d1456}.side-foot span{font-size:12px;color:#4a447a}
.avatar-chip{position:relative;top:-1.9rem;height:0;margin-bottom:-1rem;padding-right:2.8rem;display:flex;justify-content:flex-end;align-items:center;gap:10px}
.avatar-chip i{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-weight:700;color:#fff;
 background:linear-gradient(135deg,#6d3fd0,#8b5cf6);box-shadow:0 6px 14px #6d3fd04d}
.avatar-chip span{font-size:13px;color:#1d1456;font-weight:600}
@media(max-width:700px){.avatar-chip span{display:none}}

.banner{position:relative;display:flex;justify-content:space-between;align-items:center;gap:20px;padding:22px 30px;margin-bottom:16px;
 border-radius:24px;overflow:hidden;background:linear-gradient(110deg,#f2eaff 0%,#e3d4fb 60%,#d6c2f8 100%);border:1px solid #e3d8fa}
.banner .main-title{font-size:clamp(22px,2.4vw,30px);font-weight:800;color:#1d1456;line-height:1.2}
.banner p{margin:6px 0 0;color:#443e73}
.banner svg{height:118px;width:auto;flex:none}
@media(max-width:700px){.banner svg{display:none}}
.explain{margin:0 0 16px;padding:11px 16px;border-radius:14px;border:1px solid #e7dffa;background:#ffffffcc;color:#443e73;font-size:14.5px;line-height:1.5}
.explain b{color:#6d3fd0;margin-right:8px}

.st-key-hero{position:relative;padding:28px 34px 26px;margin-bottom:6px;border-radius:26px;border:1px solid #e3d8fa;min-height:180px;
 background:url("data:image/svg+xml;base64,__HERO__") no-repeat right 28px center/auto 92%,linear-gradient(110deg,#f2eaff 0%,#e3d4fb 60%,#d4bff8 100%)}
.hello-h{font-size:clamp(26px,3vw,38px);font-weight:800;color:#1d1456;line-height:1.2}
.hello-p{color:#443e73;font-size:17px;margin:6px 0 14px}
.st-key-hero [data-baseweb="select"]>div{background:#4d2aa8;border:0;border-radius:999px;min-height:44px;box-shadow:0 8px 18px #4d2aa855}
.st-key-hero [data-baseweb="select"] *{color:#fff!important;fill:#fff!important;font-weight:600}
@media(max-width:900px){.st-key-hero{background-image:linear-gradient(110deg,#f2eaff 0%,#e3d4fb 60%,#d4bff8 100%)}}

.kpi{position:relative;display:flex;flex-direction:column;gap:8px;padding:16px 18px 52px;min-height:158px;border-radius:22px;overflow:hidden;
 background:#fff;border:1px solid #e7dffa;box-shadow:0 8px 26px #6d3fd014}
.kpi-top{display:flex;align-items:center;gap:10px;min-width:0}
.kpi-ico{flex:none;width:44px;height:44px;border-radius:50%;display:grid;place-items:center}
.kpi-ico svg{width:22px;height:22px}
.kpi-label{font-size:14px;color:#1d1456;font-weight:600;line-height:1.25}
.kpi-value{position:relative;z-index:1;font-size:clamp(24px,2.2vw,32px);font-weight:800;color:#1d1456;line-height:1.1;white-space:nowrap}
.kpi-sub{position:relative;z-index:1;display:flex;align-items:center;flex-wrap:wrap;gap:4px 6px;font-size:12px;color:#4a447a}
.kpi-sub em{font-style:normal;white-space:nowrap}
.dl{padding:1px 7px;border-radius:6px;font-weight:700;white-space:nowrap}.dl.up{background:#dcf6ee;color:#14825f}.dl.down{background:#fde6ea;color:#c0304f}.dl.flat{background:#efeaf9;color:#4a447a}
.kpi .spark{position:absolute;left:0;right:0;bottom:0;width:100%;height:44px}

.cardh{display:flex;align-items:center;gap:12px;margin-bottom:8px}
.cardh i{flex:none;width:42px;height:42px;border-radius:13px;background:#f0e9fe;color:#6d3fd0;display:grid;place-items:center}
.cardh svg{width:22px;height:22px}
.cardh>div{min-width:0}.cardh b{display:block;font-size:19px;font-weight:700;color:#1d1456;line-height:1.2}
.cardh span{display:block;color:#4a447a;font-size:13px}
.leg{display:flex;gap:10px;align-items:center;margin:9px 0;font-size:14px;color:#1d1456}
.leg i{flex:none;width:12px;height:12px;border-radius:50%}
.leg b{flex:1;min-width:0;font-weight:500;line-height:1.25}.leg span{flex:none;font-weight:700}
.top{display:flex;align-items:center;gap:12px;margin:16px 0}
.top .n{flex:none;width:28px;height:28px;border-radius:50%;background:#f1ebfd;display:grid;place-items:center;font-weight:700;font-size:13px;color:#1d1456}
.top .tb{flex:1;min-width:0}
.top .tl{display:flex;justify-content:space-between;gap:8px;align-items:baseline;margin-bottom:5px}
.top .nm{min-width:0;font-size:14px;font-weight:600;color:#1d1456;overflow-wrap:anywhere}
.top .amt{flex:none;font-weight:700;font-size:14px;color:#1d1456}
.top .bar{display:block;height:8px;border-radius:9px;background:#efe9fb}
.top .bar i{display:block;height:100%;border-radius:9px;background:linear-gradient(90deg,#6d3fd0,#a07cf0)}
.st-key-card-insights{background:linear-gradient(120deg,#f1e8ff,#e2d3fb)!important;position:relative;overflow:hidden}
.insight{display:flex;gap:10px;align-items:flex-start;margin:14px 0;color:#1d1456;font-size:14.5px;line-height:1.45}
.insight svg{flex:none;width:20px;height:20px;margin-top:1px;color:#6d3fd0}
.insight-art{display:block;width:150px;max-width:50%;margin:8px 0 0 auto}
[class*="st-key-qa-"] button{width:100%;min-height:48px;justify-content:flex-start;padding:0 16px;border-radius:14px;background:#faf7ff;border:1px solid #e7dffa;font-size:14px}
[class*="st-key-qa-"] button:hover{background:#f1e9ff}
.st-key-link-viewall button{color:#6d3fd0;font-weight:700;border:0;background:transparent;justify-content:flex-start;padding:0}

.hero{text-align:center;padding:10px 0}.hero h1{font-size:clamp(26px,3vw,38px)}.hero p{color:#443e73;max-width:560px;margin:auto;font-size:17px}
.st-key-cta{max-width:460px;margin:auto;text-align:center}
.howto,.plain{display:flex;gap:10px;align-items:flex-start;margin:6px 0 10px;padding:10px 14px;border-radius:14px;font-size:13.5px;line-height:1.5}
.howto{background:#f6f1ff;border:1px solid #e7dffa;color:#443e73}.plain{background:#effaf8;border:1px solid #cfeee9;color:#255f59}
.howto svg,.plain svg{flex:none;width:18px;height:18px;margin-top:2px}.howto svg{color:#6d3fd0}.plain svg{color:#17776e}
.howto b{color:#6d3fd0;margin-right:6px}.plain b{color:#17776e;margin-right:6px}
.status{display:inline-block;margin:6px 0 6px;padding:2px 12px;border-radius:99px;color:#fff;font-weight:700;font-size:13px}
.order-title{font-size:18px;font-weight:800;color:#1d1456}
.order-lines{line-height:1.8;font-size:14.5px;color:#1d1456}
.steps{display:flex;gap:6px;margin:10px 0 8px;flex-wrap:wrap}
.steps span{flex:1;min-width:84px;text-align:center;padding:6px 8px;border-radius:99px;font-size:12px;font-weight:700;background:#efeaf9;color:#4a447a}
.steps span.done{background:#dcf6ee;color:#14825f}.steps span.now{background:linear-gradient(90deg,#6d3fd0,#8b5cf6);color:#fff}
.pimg{display:grid;place-items:center;height:150px;border-radius:14px;font-size:44px;background:linear-gradient(135deg,#f1e9ff,#ddd0fa)}
[data-testid="stImage"] img{border-radius:14px;object-fit:cover}
.empty{display:flex;flex-direction:column;align-items:center;text-align:center;padding:26px 16px;border-radius:20px;border:1.5px dashed #cdbcf3;background:#ffffffb3}
.empty svg{width:120px;height:90px}.empty b{font-size:17px;color:#1d1456;margin-top:6px}.empty span{color:#4a447a;font-size:14px;max-width:420px}
</style>
"""

_MONEY = _re.compile(r"^(-?)([₹$€£])([\d,]+(?:\.\d+)?)$")


def money(value, symbol: str = "₹") -> str:
    """Short money text that never gets cut off: ₹1.45 L, ₹12,079, $1.4K."""
    v = float(value)
    sign, v = ("-" if v < 0 else ""), abs(v)
    if symbol == "₹":
        text = f"{v / 1e7:.2f} Cr" if v >= 1e7 else f"{v / 1e5:.2f} L" if v >= 1e5 else f"{v:,.0f}"
    else:
        text = f"{v / 1e6:.2f}M" if v >= 1e6 else f"{v / 1e3:.1f}K" if v >= 1e4 else f"{v:,.0f}"
    return f"{sign}{symbol}{text}"


def axis_label(v: float, symbol: str = "₹") -> str:
    """Compact axis text: 50k, 1L, 1.5L (or K/M for other currencies)."""
    if symbol == "₹":
        if v >= 1e5:
            return f"{v / 1e5:.1f}".rstrip("0").rstrip(".") + "L"
    elif v >= 1e6:
        return f"{v / 1e6:.1f}".rstrip("0").rstrip(".") + "M"
    return f"{v / 1e3:.0f}k" if v >= 1e3 else f"{v:.0f}"


# One plain sentence for each number the shopkeeper sees.
METRIC_HELP = {
    "Total Customers": "Everyone who has bought from you.",
    "Total Spend": "All the money customers have paid.",
    "Total Orders": "Number of separate orders placed.",
    "Average Order Value": "The average bill per order.",
    "Avg Spend per Customer": "Total sales divided by the number of customers.",
    "Avg Spend / Customer": "Total sales divided by the number of customers.",
    "Top 10% Spenders Share": "Share of your sales that comes from your best 10% of customers. High means you depend on a few people.",
    "Top 20% Spenders Share": "Share of your sales that comes from your best 20% of customers.",
    "Top 10% Revenue Share": "Share of your sales that comes from your best 10% of customers.",
    "Top 20% Revenue Share": "Share of your sales that comes from your best 20% of customers.",
    "Top 10 Customers Share": "Share of your sales that comes from your ten biggest customers.",
    "Median Spend / Customer": "The middle customer's spend. Not pulled up by a few big spenders.",
    "Customers in View": "Customers matching the filter you chose.",
    "Segment Revenue": "Total sales from the customers in view.",
    "Avg Orders / Customer": "How many orders a customer places on average.",
    "Avg Recency": "Average days since customers last bought. Lower is better.",
    "Avg Frequency": "Average number of orders per customer.",
    "Avg Monetary": "Average total spend per customer.",
    "High-risk customers": "Customers likely to stop buying. Contact them first.",
    "Past spend at risk": "What the high-risk customers have spent so far. This is the sales you could lose.",
    "Active offers": "Discounts running today.", "Upcoming": "Discounts that start later.",
    "Expired": "Discounts that have ended.", "Average discount": "The usual size of your discounts.",
    "Customers targeted": "How many customers are in your campaign list.",
    "Duplicate Rows": "Repeated rows in your data. They are removed so sales are not counted twice.",
}

TIPS = {
    "Customer Analytics Dashboard": ("A one-page health check: sales, orders and who your best customers are.",
                                     "Spot trends and see how much your top customers matter."),
    "Shop Manager": ("Where you enter products, offers and sales. Whatever you add flows into every report and into the customer's own page.",
                     "Add a product, then record each sale as it happens."),
    "Customer Segmentation": ("Groups customers who shop alike (big spenders, regulars, drifting away) by spend, orders and how recently they bought.",
                              "Treat each group differently: reward the best, win back the ones slipping away."),
    "Spending Analysis": ("Shows how much customers spend and which customers or categories bring in most of the money.",
                          "Find out if a few customers carry your sales."),
    "RFM Analysis & Reports": ("Scores each customer from 1 to 5 on Recency (how recently they bought), Frequency (how often) and Monetary (how much).",
                               "Spot loyal customers (high scores) and those fading away (low recency)."),
    "Customer Overview": ("Look up any one customer: what they spent, how often they buy and which group they are in.",
                          "Check a customer before you call them or offer them a deal."),
    "Customer Insights": ("Turns every customer into a simple type, with the best offer, channel and timing to reach them.",
                          "Download the campaign list and message the right people."),
    "Churn Prediction": ("Estimates who is likely to stop buying, based on how long they have been silent.",
                         "Contact high-risk customers first, before you lose them."),
    "Discount Analysis": ("Shows which customer groups your discounts reach and whether each discount raised sales.",
                          "Fill groups with no offer, and repeat the offers that worked."),
    "Dataset Information": ("A check-up of your data: missing values, repeated rows and what each column holds.",
                            "Make sure the numbers behind your reports are clean."),
}

SECTION_TIPS = {
    "Business Overview": "Your key numbers at a glance. Hover over the ⓘ on a number for its meaning.",
    "Monthly Sales Overview": "Total sales for each month. A rising line means growth.",
    "Top 10 Customers": "Your ten biggest spenders. Look after them first.",
    "Segment Revenue Snapshot": "How much money each customer group brings in.",
    "Customer Purchase Distribution": "How many customers fall into each spending range.",
    "Recent Transactions": "The latest sales that were recorded.",
    "Customer Map": "Each dot is one customer. Dots of the same colour belong to the same group.",
    "Segment Summary Table": "Average spend and orders for each group.",
    "Customer Segment Assignments": "Which group each customer belongs to.",
    "What-if Revenue Simulator": "See how much extra you would earn if customers spent a little more.",
    "Breakdown by Category / Demographic Column": "Compare spending across categories or any other column.",
    "Transaction Amount Distribution": "How big a typical bill is.",
    "Top 10 Spenders Concentration": "How much of your income depends on your top ten customers.",
    "Descriptive Sales Statistics": "Averages and spread of your sales figures.",
    "Recency and Frequency Heatmap": "Darker boxes hold more customers. Recent and frequent buyers are the best.",
    "RFM Customer Table": "Every customer with their Recency, Frequency and Monetary scores.",
    "Download Reports": "Save these lists as files.",
    "Customer Spotlight": "Pick one customer to see their details.",
    "Customer Details": "The full list of customers and their numbers.",
    "Dataset Preview": "The first rows of your data.",
    "Column Information": "What each column holds and how many values are missing.",
    "Explore a Column": "Pick a column to see how its values are spread.",
    "Download Cleaned Dataset": "Get the cleaned data as a file.",
    "Business Recommendations": "Plain advice worked out from all your customers.",
    "Customer Recommendations": "Choose a customer type to see what to offer them.",
    "Customer Insight Card": "One customer's type and the best way to reach them.",
    "Campaign List": "A ready contact list with the offer, channel and timing for each customer.",
    "Do your offers reach every group?": "A group with no live offer is missing out. The warnings below say what to add.",
    "How each discount performed": "Sales lift compares units sold during the discount with the same number of days before it.",
}




def explain(text: str, title: str = "What is this?") -> None:
    """A short, friendly explanation box."""
    st.markdown(f'<div class="explain"><b>{html.escape(title)}</b>{html.escape(text)}</div>', unsafe_allow_html=True)


def section(title: str, *_, **__) -> None:
    """A section heading with one line explaining it."""
    st.subheader(title)
    if title in SECTION_TIPS:
        st.caption(SECTION_TIPS[title])


# ------------------------------------------------------------------ illustrations

DEFS = ('<defs><linearGradient id="gA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#a07cf0"/>'
        '<stop offset="1" stop-color="#6d3fd0"/></linearGradient><linearGradient id="gB" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#e2d6fb"/><stop offset="1" stop-color="#b9a2f2"/></linearGradient></defs>')


def _star(x, y, s=8, c="#fff"):
    k = s * .28
    return (f'<path d="M{x} {y - s}L{x + k} {y - k}L{x + s} {y}L{x + k} {y + k}L{x} {y + s}L{x - k} {y + k}'
            f'L{x - s} {y}L{x - k} {y - k}Z" fill="{c}"/>')


_BLOBS = '<circle cx="118" cy="72" r="62" fill="#fff" opacity=".28"/><circle cx="262" cy="92" r="68" fill="#fff" opacity=".22"/>'
_SPARK = _star(44, 38, 9) + _star(150, 24, 6) + _star(346, 70, 7) + _star(30, 108, 5, "#fff")

ART_PARTS = {
    "growth": (
        '<rect x="160" y="132" width="196" height="8" rx="4" fill="#fff" opacity=".75"/>'
        '<rect x="178" y="100" width="30" height="32" rx="8" fill="url(#gB)"/>'
        '<rect x="218" y="78" width="30" height="54" rx="8" fill="url(#gA)" opacity=".85"/>'
        '<rect x="258" y="56" width="30" height="76" rx="8" fill="url(#gA)"/>'
        '<rect x="298" y="32" width="30" height="100" rx="8" fill="url(#gA)"/>'
        '<polyline points="140,104 190,80 238,92 318,38" fill="none" stroke="#5b2fc0" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
        '<polygon points="336,26 329.9,38 320.7,24.8" fill="#5b2fc0"/>'
        '<circle cx="140" cy="104" r="7" fill="#fff" stroke="#5b2fc0" stroke-width="4"/>'
        '<g transform="rotate(-8 98 54)"><rect x="70" y="26" width="56" height="56" rx="16" fill="#fff" opacity=".92"/>'
        '<circle cx="98" cy="48" r="7" fill="#6d3fd0"/><path d="M84 70q14-20 28 0z" fill="#8b5cf6"/></g>'),
    "people": (
        '<g stroke="#fff" stroke-width="2.5" opacity=".8"><path d="M230 75L140 45M230 75L150 112M230 75L320 48M230 75L318 110"/></g>'
        '<circle cx="230" cy="75" r="36" fill="url(#gA)"/><circle cx="230" cy="65" r="11" fill="#fff"/><path d="M211 92q19-28 38 0z" fill="#fff"/>'
        '<circle cx="140" cy="45" r="17" fill="url(#gB)"/><circle cx="150" cy="112" r="13" fill="url(#gA)" opacity=".8"/>'
        '<circle cx="320" cy="48" r="15" fill="url(#gB)"/><circle cx="318" cy="110" r="19" fill="url(#gA)" opacity=".6"/>'
        '<circle cx="140" cy="45" r="5" fill="#fff"/><circle cx="320" cy="48" r="5" fill="#fff"/>'),
    "tag": (
        '<path d="M196 28h74q8 0 13 6l34 41-34 41q-5 6-13 6h-74q-14 0-14-14V42q0-14 14-14z" fill="url(#gA)"/>'
        '<circle cx="204" cy="50" r="6" fill="#fff"/><text x="248" y="92" text-anchor="middle" font-size="46" font-weight="800" fill="#fff" '
        'font-family="Plus Jakarta Sans,sans-serif">%</text>'
        '<circle cx="132" cy="102" r="24" fill="url(#gB)"/><circle cx="132" cy="102" r="15" fill="none" stroke="#fff" stroke-width="3"/>'
        '<circle cx="104" cy="52" r="14" fill="url(#gA)" opacity=".7"/><circle cx="332" cy="112" r="12" fill="url(#gB)"/>'),
    "table": (
        '<rect x="150" y="22" width="196" height="112" rx="16" fill="#fff" opacity=".95"/><rect x="150" y="22" width="196" height="30" rx="16" fill="url(#gA)"/>'
        '<rect x="150" y="38" width="196" height="14" fill="url(#gA)"/>'
        '<g fill="url(#gB)"><rect x="166" y="64" width="70" height="9" rx="4"/><rect x="166" y="86" width="52" height="9" rx="4"/><rect x="166" y="108" width="82" height="9" rx="4"/></g>'
        '<g fill="url(#gA)" opacity=".85"><rect x="262" y="94" width="14" height="26" rx="4"/><rect x="284" y="78" width="14" height="42" rx="4"/>'
        '<rect x="306" y="62" width="14" height="58" rx="4"/></g><circle cx="108" cy="92" r="26" fill="url(#gB)"/><path d="M108 92V66a26 26 0 0 1 22 40z" fill="#6d3fd0"/>'),
}
PAGE_ART = {
    "Shop Manager": "growth", "Customer Analytics Dashboard": "growth", "Spending Analysis": "growth",
    "Customer Segmentation": "people", "Customer Overview": "people", "Customer Insights": "people", "Churn Prediction": "people",
    "Discount Analysis": "tag", "RFM Analysis & Reports": "table", "Dataset Information": "table",
}


def art(kind: str = "growth") -> str:
    """A 360x150 illustration to sit on a lavender banner."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 150" aria-hidden="true">{DEFS}{_BLOBS}'
            f'{ART_PARTS.get(kind, ART_PARTS["growth"])}{_SPARK}</svg>')


def banner(title: str, subtitle: str, kind: str | None = None) -> None:
    st.markdown(f'<div class="banner"><div><div class="main-title">{html.escape(title)}</div><p>{html.escape(subtitle)}</p></div>'
                f'{art(kind or PAGE_ART.get(title, "growth"))}</div>', unsafe_allow_html=True)
    if title in TIPS:
        what, use = TIPS[title]
        explain(f"{what} Use it to: {use}")


EMPTY_ART = (f'<svg viewBox="0 0 120 90" aria-hidden="true">{DEFS}<ellipse cx="60" cy="79" rx="36" ry="7" fill="#e6dcfb"/>'
             '<path d="M30 38l30-16 30 16v26l-30 16-30-16z" fill="url(#gB)"/><path d="M30 38l30 16 30-16M60 54v26" stroke="#fff" '
             'stroke-width="3" fill="none"/><path d="M60 22V10M44 29l-6-9M76 29l6-9" stroke="#7c4dd8" stroke-width="3" stroke-linecap="round"/></svg>')


def empty_state(title: str, text: str) -> None:
    """A friendly illustrated empty screen."""
    st.markdown(f'<div class="empty">{EMPTY_ART}<b>{html.escape(title)}</b><span>{html.escape(text)}</span></div>',
                unsafe_allow_html=True)


# ------------------------------------------------------------------ cards

ICONS = {
    "people": "M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z",
    "wallet": "M21 18v1c0 1.1-.9 2-2 2H5c-1.11 0-2-.9-2-2V5c0-1.1.89-2 2-2h14c1.1 0 2 .9 2 2v1h-9c-1.11 0-2 .9-2 2v8c0 1.1.89 2 2 2h9zm-9-2h10V8H12v8zm4-2.5c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5z",
    "bag": "M18 6h-2c0-2.21-1.79-4-4-4S8 3.79 8 6H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm-6-2c1.1 0 2 .9 2 2h-4c0-1.1.9-2 2-2zm0 10c-2.76 0-5-2.24-5-5h2c0 1.66 1.34 3 3 3s3-1.34 3-3h2c0 2.76-2.24 5-5 5z",
    "star": "M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z",
    "chart": "M5 9.2h3V19H5zM10.6 5h2.8v14h-2.8zm5.6 8H19v6h-2.8z",
    "trophy": "M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94.63 1.5 1.98 2.63 3.61 2.96V19H7v2h10v-2h-4v-3.1c1.63-.33 2.98-1.46 3.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2zM5 8V7h2v3.82C5.84 10.4 5 9.3 5 8zm14 0c0 1.3-.84 2.4-2 2.82V7h2v1z",
    "bulb": "M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z",
    "bolt": "M7 2v11h3v9l7-12h-4l4-8z",
    "check": "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z",
}


def icon(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def card_head(name: str, title: str, sub: str = "") -> str:
    sub_html = f"<span>{html.escape(sub)}</span>" if sub else ""
    return f'<div class="cardh"><i>{icon(name)}</i><div><b>{html.escape(title)}</b>{sub_html}</div></div>'


def sparkline(values: list[float], uid: str, color: str = "#7c4dd8") -> str:
    """A small smooth area chart for the corner of a KPI card."""
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    pts = [(i * 120 / (len(values) - 1), 36 - (v - lo) / span * 30) for i, v in enumerate(values)]
    path = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mx = (x0 + x1) / 2
        path += f" C{mx:.1f} {y0:.1f} {mx:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    return (f'<svg class="spark" viewBox="0 0 120 44" preserveAspectRatio="none" aria-hidden="true"><defs>'
            f'<linearGradient id="sp{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{color}" stop-opacity=".28"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>'
            f'<path d="{path} L120 44 L0 44Z" fill="url(#sp{uid})"/><path d="{path}" fill="none" stroke="{color}" stroke-width="2" '
            f'vector-effect="non-scaling-stroke"/></svg>')


def kpi_card(name: str, label: str, value: str, delta: float | None = None, series: list[float] | None = None,
             tint: str = "#ece4fd", ink: str = "#6d3fd0") -> str:
    """One white KPI card: icon and label on top, big number, change vs last month, sparkline along the bottom."""
    chip = ""
    if delta is not None:
        kind, arrow = ("flat", "→") if abs(delta) < 0.5 else (("up", "↑") if delta > 0 else ("down", "↓"))
        chip = f'<div class="kpi-sub"><span class="dl {kind}">{arrow} {delta:+.0f}%</span><em>vs last month</em></div>'
    return (f'<div class="kpi"><div class="kpi-top"><div class="kpi-ico" style="background:{tint};color:{ink}">{icon(name)}</div>'
            f'<div class="kpi-label">{html.escape(label)}</div></div><div class="kpi-value">{html.escape(value)}</div>{chip}'
            f'{sparkline(series or [], label.replace(" ", ""), ink)}</div>')


def howto(text: str) -> None:
    """Plain-language guide shown above a chart."""
    st.markdown(f'<div class="howto">{icon("bulb")}<span><b>How to read this</b>{html.escape(text)}</span></div>', unsafe_allow_html=True)


def plain(text: str) -> None:
    """The chart's message in one plain sentence, shown below it."""
    st.markdown(f'<div class="plain">{icon("check")}<span><b>In plain words</b>{html.escape(text)}</span></div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ sidebar

_LOGO = (f'<svg viewBox="0 0 64 56" aria-hidden="true">{DEFS}<rect x="4" y="34" width="10" height="18" rx="4" fill="url(#gB)"/>'
         '<rect x="18" y="24" width="10" height="28" rx="4" fill="url(#gA)" opacity=".85"/>'
         '<rect x="32" y="10" width="10" height="42" rx="4" fill="url(#gA)"/>' + _star(52, 14, 9, "#6d3fd0") + _star(58, 30, 4, "#8b5cf6") + "</svg>")


def sidebar_header(name: str, role: str = "Shop keeper") -> None:
    install_metric_helpers()
    inject_theme()
    st.markdown(CSS.replace("__HERO__", HERO_B64), unsafe_allow_html=True)
    st.sidebar.markdown(f'<div class="side-logo">{_LOGO}<div class="side-name">Customer<br>Analytics</div>'
                        f'<div class="side-tag">Understand • Analyse • Grow</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="avatar-chip" title="{html.escape(role)}"><span>{html.escape(name)}</span>'
                f'<i>{html.escape(name[:1].upper())}</i></div>', unsafe_allow_html=True)


def sidebar_footer() -> None:
    st.sidebar.markdown('<div class="side-foot"><b>Powered by Insights ✦</b><span>Turn Data into Growth</span></div>',
                        unsafe_allow_html=True)


HERO_B64 = base64.b64encode(art("growth").encode()).decode()


def install_metric_helpers() -> None:
    """Every st.metric gets short money text (never cut off with ...) and a one-line explanation."""
    from streamlit.delta_generator import DeltaGenerator
    if getattr(DeltaGenerator, "_ci_metric", False):
        return
    original = DeltaGenerator.metric

    def metric(self, label, value, *args, **kwargs):
        exact = None
        match = _MONEY.match(value.strip()) if isinstance(value, str) else None
        if match:
            exact = value
            number = float(match.group(3).replace(",", "")) * (-1 if match.group(1) else 1)
            value = money(number, match.group(2))
        if kwargs.get("help") is None:
            tip = METRIC_HELP.get(label, "")
            if exact:
                tip = (tip + " " if tip else "") + f"Exact amount: {exact}"
            if tip:
                kwargs["help"] = tip
        return original(self, label, value, *args, **kwargs)

    DeltaGenerator.metric = metric
    DeltaGenerator._ci_metric = True



def store_csv(key: str) -> None:
    """Keep the upload across reruns, whichever uploader it came from."""
    file = st.session_state[key]
    st.session_state["csv"] = file.getvalue() if file else None
    st.session_state["csv_name"] = file.name if file else ""


UPLOAD_TYPES = ["csv", "xlsx", "xlsm"]


def read_upload(data: bytes, name: str = ""):
    """Read an uploaded CSV or Excel file (the first sheet of a workbook) into a DataFrame."""
    import io

    import pandas as pd
    if name.lower().endswith((".xlsx", ".xlsm")):
        return pd.read_excel(io.BytesIO(data), engine="openpyxl")
    return pd.read_csv(io.BytesIO(data))


WELCOME = """
<style>
body{margin:0;color:#1d1456;font:14px 'Source Sans 3',system-ui,sans-serif}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:18px;padding:6px}
.card{border:1px solid #e3d8fa;border-radius:14px;background:#ffffff;padding:16px;cursor:pointer;transition:.25s}
.card:hover,.card:focus,.card.on{transform:translateY(-5px);border-color:#7c4dd8;box-shadow:0 0 22px #7c4dd833}
.card svg{width:100%;height:120px}h3{margin:8px 0;font-size:17px}p{color:#4a447a;margin:0}
.more{max-height:0;overflow:hidden;color:#0f8a80;transition:.3s}.on .more{max-height:80px;margin-top:8px}
#net{width:100%;max-height:260px}.n{cursor:pointer}.n:hover circle,.n:focus circle{stroke:#fff;stroke-width:3}text{fill:#1d1456;font-size:13px;font-weight:600}
#say{text-align:center;color:#0f8a80;min-height:22px}
</style>
<div class="g" id="cards"></div><svg id="net" viewBox="0 0 600 220"></svg><div id="say" aria-live="polite">Select a segment to learn about it.</div>
<script>
const c=(x,y,r,f)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"/>`,l=(d,s)=>`<path d="${d}" fill="none" stroke="${s}" stroke-width="2"/>`;
const hub=l("M100 60L40 20M100 60L165 18M100 60L30 95M100 60L170 90M100 60L100 5","#8fb7f0")+c(100,60,32,"#6d3fd0")+c(100,50,10,"#fff")+c(100,78,16,"#fff")+c(40,20,9,"#7c4dd8")+c(165,18,9,"#6fcfc8")+c(30,95,9,"#8fb7f0")+c(170,90,9,"#f0a35e");
const plot=l("M20 5V105H190","#9d93c6")+l("M30 95L60 65L85 75L120 35L145 50L175 10","#7c4dd8")+c(60,40,7,"#6fcfc8")+c(85,75,7,"#7c4dd8")+c(120,35,9,"#8fb7f0")+c(150,80,10,"#f08f8f")+c(175,10,7,"#6fcfc8");
const funnel=`<path d="M60 20H140L112 65V105L90 92V65Z" fill="#7c6be0"/>`+l("M10 40h30v45H10zM18 52h14M18 62h14M18 72h14","#4a447a")+l("M140 35h50M130 55h60M118 80h72","#6fcfc8")+c(80,8,5,"#8fb7f0")+c(105,5,6,"#6fcfc8")+c(125,10,4,"#f08f8f");
[["Know every customer beyond the numbers","Find Champions, loyal and at-risk customers from their behaviour.",hub,"Open Customer Overview to spotlight any customer."],
["Segment smarter. Retain longer. Grow faster.","K-Means and RFM scoring group customers for targeted campaigns.",plot,"Change the number of clusters with the sidebar slider."],
["Add sales or upload a CSV to unlock insights","Turn your sales into segments, churn risk and spending analysis.",funnel,"Needs a customer ID and a sales amount for each sale."]]
.forEach(([t,d,a,m])=>{const e=document.createElement("div");e.className="card";e.tabIndex=0;
e.innerHTML=`<svg viewBox="0 0 200 110">${a}</svg><h3>${t}</h3><p>${d}</p><p class="more">${m}</p>`;
e.onclick=e.onkeydown=()=>e.classList.toggle("on");cards.appendChild(e)});
const N=[["Champions",170,45,20,"#7c4dd8","Recent, frequent, high spend. Reward them."],["Loyal Customers",390,30,18,"#6fcfc8","Regular buyers. Offer upgrades."],["Needs Attention",520,90,11,"#f0a35e","Activity is slipping. Re-engage soon."],["At Risk",440,170,17,"#f08f8f","Haven’t bought lately. Win them back."],["Promising",80,110,12,"#8fb7f0","New or light buyers. Encourage a repeat order."],["Potential",190,185,14,"#d6a8f0","Mid-tier shoppers with room to grow."]];
net.innerHTML=N.map(n=>l(`M300 110L${n[1]} ${n[2]}`,n[4])).join("")+l("M170 45L390 30L520 90L440 170M170 45L80 110L190 185","#b9a2f2")+'<text x="300" y="140" text-anchor="middle">AI segment map</text>'+c(300,110,10,"#b9a2f2")+
N.map((n,i)=>`<g class="n" tabindex="0" data-i="${i}">${c(n[1],n[2],n[3],n[4])}<text x="${n[1]}" y="${n[2]+n[3]+15}" text-anchor="middle">${n[0]}</text></g>`).join("");
document.querySelectorAll(".n").forEach(g=>g.onclick=g.onmouseenter=g.onfocus=()=>say.textContent=N[g.dataset.i][0]+": "+N[g.dataset.i][5]);
</script>
"""


def welcome() -> None:
    st.markdown('<div class="hero"><h1>Know your customers. Grow your shop.</h1><p>Record your sales or upload a CSV or Excel file, and see who your '
                'best customers are, who is drifting away, and which offers to send each of them.</p></div>', unsafe_allow_html=True)
    with st.container(key="cta"):
        st.file_uploader("Upload your sales file (CSV or Excel) to begin", type=UPLOAD_TYPES, key="main_csv", on_change=store_csv, args=("main_csv",))
        st.caption("Or turn on the built-in sample dataset in the sidebar to preview the dashboard.")
    if hasattr(st, "iframe"):
        st.iframe(WELCOME, height="content")
    else:
        components.html(WELCOME, height=720, scrolling=True)
