"""Shared glass theme, login screen and interactive cluster graphic."""
import json

import streamlit as st
import streamlit.components.v1 as components

import google_auth
import verification
from auth import EMAIL_RULE

THEME = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root{--ink:#1d1456;--muted:#4a447a;--violet:#6d3fd0;--violet-2:#8b5cf6;--lav:#ede6fd;--line:#e7dffa;
 --teal:#6fcfc8;--peach:#f8c98e;--shadow:0 8px 26px #6d3fd014}
.stApp,.stApp *{font-family:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',sans-serif}
.stApp [data-testid="stIconMaterial"],.stApp [class*="material-symbols"],.stApp [class*="MaterialIcon"]{font-family:'Material Symbols Rounded'!important}
.stApp{font-weight:500;font-size:16px}
.stApp p,.stApp li,.stApp label,.stApp [data-testid="stMarkdownContainer"]{color:#1d1456}
[data-testid="stWidgetLabel"] p,[data-testid="stWidgetLabel"] label{color:#1d1456!important;font-weight:600!important}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] *{color:#4a447a!important;opacity:1!important;font-size:14.5px;font-weight:500}
[data-testid="stMetricLabel"] *{color:#4a447a!important;font-weight:600!important;font-size:14px!important}
[data-testid="stAlert"]{border-radius:14px}
[data-testid="stAlert"] p{font-size:15px!important;font-weight:500!important;line-height:1.5}
.stTabs [data-baseweb="tab"] p{font-weight:600;font-size:15px}
input,textarea,[data-baseweb="select"] *{font-weight:500!important;color:#1d1456}
::placeholder{color:#7a74a3!important;opacity:1!important}
h1,h2,h3,h4,h5{font-weight:800!important}
.stApp code,.stApp pre,.stApp pre *{font-family:ui-monospace,Menlo,Consolas,monospace}
.st-key-notice{background:linear-gradient(110deg,#fff3e1,#ffe6d3);border:1px solid #f3b472;border-radius:18px;padding:14px 20px;margin-bottom:14px;box-shadow:0 8px 22px #f3b47233}
.notice-text{display:flex;gap:12px;align-items:center;color:#1d1456}.notice-text>span{font-size:26px}
.notice-text b{display:block;font-size:17px}
.stApp{background:radial-gradient(circle at 100% 0,#e8dcfc 0,transparent 34%),radial-gradient(circle at 0 100%,#ece4ff 0,transparent 30%),#f5f1ff;color:var(--ink)}
h1,h2,h3,h4,.main-title{color:var(--ink)!important;font-weight:700!important;letter-spacing:-.01em}
header[data-testid="stHeader"]{background:transparent}
.block-container{padding-top:3.2rem;max-width:1500px}
[data-testid="stCaptionContainer"]{color:var(--muted)}

/* sidebar */
[data-testid="stSidebar"]{background:linear-gradient(180deg,#f4eaff 0%,#e7dbfc 55%,#d8c8f7 100%);border-right:1px solid var(--line)}
[data-testid="stSidebar"] [role="radiogroup"]{gap:2px;width:100%}
[data-testid="stSidebar"] [role="radiogroup"] label{position:relative;width:100%;padding:10px 14px;border-radius:999px;border:0;transition:background .15s}
[data-testid="stSidebar"] [data-testid="stRadioOption"] div:first-child:not(:has(p)){display:none!important}
[data-testid="stSidebar"] [role="radiogroup"] label>div:first-child:not(:has(p)){display:none}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#ffffff99}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:linear-gradient(90deg,#6d3fd0,#8b5cf6);box-shadow:0 8px 18px #6d3fd04d}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) *{color:#fff!important}
[data-testid="stSidebar"] [role="radiogroup"]>*:nth-child(6){margin-top:20px;position:relative}
[data-testid="stSidebar"] [role="radiogroup"]>*:nth-child(6)::before{content:"";position:absolute;top:-11px;left:14px;right:14px;border-top:1px solid #c7b4ee}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"]{height:1.2rem}

/* cards, metrics, charts, tables */
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:20px;padding:16px 18px;box-shadow:var(--shadow)}
[data-testid="stMetricLabel"]{color:var(--muted)}
[data-testid="stMetricValue"]{color:var(--ink);font-weight:800}
[data-testid="stPlotlyChart"]{background:#fff;border:1px solid var(--line);border-radius:20px;padding:8px;box-shadow:var(--shadow);overflow:hidden}
[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:var(--shadow)}
[class*="st-key-card-"]{background:#fff;border:1px solid var(--line);border-radius:22px;padding:20px 22px;box-shadow:var(--shadow);height:100%}
[class*="st-key-card-"] [data-testid="stPlotlyChart"]{border:0;box-shadow:none;padding:0;border-radius:0}
[data-testid="stVerticalBlockBorderWrapper"]:has(.pcard){background:#fff;border-color:var(--line);border-radius:18px}
[data-testid="stForm"]{border:1px solid var(--line);border-radius:18px;background:#fff;box-shadow:var(--shadow)}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:16px;background:#fff}
[data-testid="stFileUploaderDropzone"]{background:#faf7ff;border:1.5px dashed #b9a2f2;border-radius:14px}

/* tabs */
.stTabs [data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid var(--line)}
.stTabs [data-baseweb="tab"]{padding:10px 18px;border-radius:12px 12px 0 0;color:var(--muted)}
.stTabs [aria-selected="true"]{background:#fff;color:var(--violet);font-weight:700}

/* buttons */
.stButton button,.stDownloadButton button{border-radius:12px;border:1px solid var(--line);background:#fff;color:var(--ink);font-weight:600;transition:all .15s}
.stButton button:hover,.stDownloadButton button:hover{border-color:var(--violet-2);color:var(--violet);box-shadow:0 6px 16px #6d3fd01f}
[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"],[data-testid="stFormSubmitButton"] button{background:linear-gradient(90deg,#6d3fd0,#8b5cf6);border:0;color:#fff;border-radius:12px;font-weight:700}
[data-testid="stBaseButton-primary"]:hover,[data-testid="stFormSubmitButton"] button:hover{filter:brightness(1.08);color:#fff}
.st-key-logout button{background:#fff;border:1px solid #f1b5c0;color:#c0304f}
.st-key-logout button:hover{background:#fff1f3;color:#a3213e;border-color:#e58aa0}

/* login screen */
.st-key-nav,.st-key-card{background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow)}
.st-key-nav{padding:10px 20px;margin-bottom:30px}
.st-key-card{padding:24px}
.st-key-card [data-testid="stForm"]{border:0;padding:0;box-shadow:none}
.st-key-nav button[kind="tertiary"]{color:var(--ink);border:0;box-shadow:none;background:transparent}
.st-key-nav button:hover{color:var(--violet)}
.brand{font:800 19px 'Plus Jakarta Sans';white-space:nowrap;color:var(--ink)}
.brand i{display:inline-block;width:18px;height:18px;border-radius:50%;background:#6fcfc8;margin-right:-6px}
.brand i+i{background:#7c4dd8;margin:0 10px 0 0;position:relative;top:5px}
input[aria-label*="sername"],input[aria-label*="assword"]{background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18' fill='none' stroke='%238a84b3' stroke-width='1.6'%3E%3Ccircle cx='9' cy='6' r='3'/%3E%3Cpath d='M3 16c0-7 12-7 12 0'/%3E%3C/svg%3E") no-repeat 12px center;padding-left:40px!important}
input[aria-label*="assword"]{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18' fill='none' stroke='%238a84b3' stroke-width='1.6'%3E%3Crect x='3' y='8' width='12' height='8' rx='2'/%3E%3Cpath d='M6 8V5a3 3 0 016 0v3'/%3E%3C/svg%3E")}
/* never cut text or numbers short with "..." */
[data-testid="stMetricValue"],[data-testid="stMetricValue"] *,[data-testid="stMetricLabel"],[data-testid="stMetricLabel"] *,[data-testid="stMetricDelta"],[data-testid="stMetricDelta"] *{
 white-space:normal!important;overflow:visible!important;text-overflow:clip!important;overflow-wrap:anywhere}
[data-testid="stMetricValue"]{font-size:clamp(22px,1.9vw,32px)!important;line-height:1.2}
[data-baseweb="tag"]{max-width:100%!important}
[data-baseweb="tag"] span,[data-baseweb="select"] div[value],[data-baseweb="select"] span{max-width:none!important;overflow:visible!important;text-overflow:clip!important;white-space:normal!important}
.stApp button p,.stApp label p,.stApp [data-baseweb="tab"] p{text-overflow:clip!important}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
.or-line{display:flex;align-items:center;gap:12px;margin:14px 0 10px;color:#7a74a3;font-size:13px;font-weight:600}.or-line:before,.or-line:after{content:"";flex:1;height:1px;background:#e7dffa}.st-key-google_btn button{background:#fff url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2048%2048'%3E%3Cpath%20fill='%23EA4335'%20d='M24%209.5c3.5%200%206.6%201.2%209.1%203.6l6.8-6.8C35.8%202.4%2030.3%200%2024%200%2014.6%200%206.5%205.4%202.6%2013.2l7.9%206.1C12.4%2013.6%2017.7%209.5%2024%209.5z'/%3E%3Cpath%20fill='%234285F4'%20d='M46.5%2024.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6%203-2.2%205.5-4.7%207.2l7.6%205.9c4.4-4.1%206.9-10.1%206.9-17.6z'/%3E%3Cpath%20fill='%23FBBC05'%20d='M10.5%2028.7A14.5%2014.5%200%200%201%209.5%2024c0-1.6.3-3.2.8-4.7l-7.9-6.1A24%2024%200%200%200%200%2024c0%203.9.9%207.5%202.6%2010.8l7.9-6.1z'/%3E%3Cpath%20fill='%2334A853'%20d='M24%2048c6.5%200%2011.9-2.1%2015.9-5.8l-7.6-5.9c-2.1%201.4-4.9%202.3-8.3%202.3-6.3%200-11.6-4.1-13.5-9.8l-7.9%206.1C6.5%2042.6%2014.6%2048%2024%2048z'/%3E%3C/svg%3E") no-repeat 16px center/20px;border:1px solid #d6cdf3;color:#1d1456;font-weight:700;padding-left:40px;border-radius:10px}.st-key-google_btn button:hover{border-color:#6d3fd0;box-shadow:0 4px 14px #6d3fd022;color:#1d1456}.st-key-card input[aria-label="Verification code"]{font-size:26px;letter-spacing:10px;text-align:center;font-weight:700}
</style>
"""


def inject_theme() -> None:
    st.markdown(THEME, unsafe_allow_html=True)


def _set(key: str, value: str) -> None:
    st.session_state[key] = value


def navbar() -> None:
    with st.container(key="nav"):
        cols = st.columns([4, 1.1, 1.4, 1, .8, .9], vertical_alignment="center")
        cols[0].markdown('<div class="brand"><i></i><i></i>CUSTOMER SEGMENTATION</div>', unsafe_allow_html=True)
        links = [("K-Means", "focus", "kmeans"), ("RFM Analysis", "focus", "rfm"),
                 ("Clusters", "focus", "clusters"), ("Login", "auth", "Login"),
                 ("Sign Up", "auth", "Sign Up")]
        for col, (label, key, value) in zip(cols[1:6], links):
            col.button(label, key=f"nav_{label}", type="tertiary", on_click=_set, args=(key, value))


GRAPHIC = """
<style>
body{margin:0;font-family:'Source Sans 3',system-ui,sans-serif;color:#1d1456}
#box{height:560px;border:1px solid #e1d6fa;border-radius:14px;background:linear-gradient(150deg,#ffffff,#e9defc);position:relative;overflow:hidden}
svg{width:100%;height:430px}.c{cursor:pointer;transition:opacity .25s,transform .25s;transform-box:fill-box;transform-origin:center}
.c:hover,.c:focus{transform:scale(1.12);outline:none}.dim{opacity:.18}
text{fill:#1d1456;font-size:13px;font-weight:600}#info{position:absolute;left:22px;bottom:18px;right:230px}
#info b{display:block;font-size:17px}#info span{color:#4a447a;font-size:14px}
#rfm{position:absolute;right:20px;bottom:18px;width:180px;padding:10px;border:1px solid #e1d6fa;border-radius:12px;background:#ffffffe6;box-shadow:0 8px 20px #6d3fd01a}
#bars{display:flex;justify-content:space-around;align-items:flex-end;height:85px;margin-top:6px}
#bars button{width:46px;border:0;border-radius:4px 4px 0 0;background:linear-gradient(#a07cf0,#6d3fd0);cursor:pointer}
#bars button:hover,#bars button:focus,#rfm.on{filter:brightness(1.3)}
small{display:flex;justify-content:space-around;color:#4a447a}
@media(max-width:480px){#rfm{display:none}#info{right:20px}}
</style>
<div id="box"><svg viewBox="0 0 540 430"><g id="grid" stroke="#6d3fd01f" fill="none"></g><g id="g"></g></svg>
<div id="info" aria-live="polite"><b></b><span></span></div>
<div id="rfm">RFM analysis<div id="bars"></div><small><i>Recency</i><i>Freq.</i><i>Monetary</i></small></div></div>
<script>
const focus=__FOCUS__,$=s=>document.querySelector(s),NS="http://www.w3.org/2000/svg";
const add=(p,t,a)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e};
for(let i=0;i<=8;i++){const d=i*28;
 [[45+d,300-d/2,270+d,412-d/2],[495-d,300-d/2,270-d,412-d/2],[45+d,300-d/2,45+d,110-d/2],[495-d,300-d/2,495-d,110-d/2]]
 .forEach(l=>add($("#grid"),"line",{x1:l[0],y1:l[1],x2:l[2],y2:l[3]}))}
const data=[["Champions",150,125,"#7c4dd8","Recent, frequent, high spend. Reward them."],
["Loyal customers",370,120,"#6fcfc8","Buy regularly. Offer upgrades and referrals."],
["Potential",262,200,"#8fb7f0","Mid-tier shoppers who can grow with the right offer."],
["Promising",175,300,"#d6a8f0","Newer or light buyers. Encourage a second purchase."],
["At risk",395,285,"#f08f8f","Haven’t bought lately. Send a win-back offer."]];
data.forEach(d=>add($("#g"),"line",{x1:262,y1:200,x2:d[1],y2:d[2],stroke:d[3],opacity:.6}));
const intro={kmeans:["K-Means clustering","Groups customers with similar spend, order count and recency."],
rfm:["RFM analysis","Scores each customer on Recency, Frequency and Monetary value."],
clusters:["Explore the clusters","Hover over or tap a cluster to see what it means."]}[focus];
const show=a=>{$("#info b").textContent=a[0];$("#info span").textContent=a[1]};
data.forEach(d=>{const g=add($("#g"),"g",{class:"c",tabindex:0});
 for(let i=0;i<11;i++){const a=i*2.4,r=26+(i*13)%22;add(g,"circle",{cx:d[1]+r*Math.cos(a),cy:d[2]+r*Math.sin(a),r:5+i%3,fill:d[3],opacity:.75})}
 add(g,"circle",{cx:d[1],cy:d[2],r:17,fill:d[3]});
 add(g,"text",{x:d[1],y:d[2]-54,"text-anchor":"middle"}).textContent=d[0];
 const on=()=>{document.querySelectorAll(".c").forEach(c=>c.classList.toggle("dim",c!==g));show([d[0],d[4]])};
 const off=()=>{document.querySelectorAll(".c").forEach(c=>c.classList.remove("dim"));show(intro)};
 g.onmouseenter=g.onfocus=g.onclick=on;g.onmouseleave=g.onblur=off});
[["Recency","Days since the last purchase. Fewer is better.",50],["Frequency","How often a customer orders.",68],["Monetary","How much a customer spends in total.",85]]
.forEach(m=>{const b=document.createElement("button");b.style.height=m[2]+"px";b.ariaLabel=m[0];b.onmouseenter=b.onclick=b.onfocus=()=>show(m);$("#bars").appendChild(b)});
if(focus==="rfm")$("#rfm").classList.add("on");
if(!matchMedia("(prefers-reduced-motion: reduce)").matches)$("#box").onmousemove=e=>{const r=e.currentTarget.getBoundingClientRect();
 $("#g").setAttribute("transform",`translate(${(e.clientX-r.left-r.width/2)/45},${(e.clientY-r.top-215)/45})`)};
show(intro);
</script>
"""


def cluster_graphic() -> None:
    html = GRAPHIC.replace("__FOCUS__", json.dumps(st.session_state.get("focus", "clusters")))
    if hasattr(st, "iframe"):
        st.iframe(html, height=580)
    else:
        components.html(html, height=580)


def login_page(login_user, add_user) -> None:
    inject_theme()
    st.session_state.setdefault("auth", "Login")
    navbar()
    st.session_state["auth_pick"] = st.session_state["auth"]
    left, right = st.columns([1, 1.12], gap="large")
    with right:
        cluster_graphic()
    with left:
        st.title("CUSTOMER SEGMENTATION")
        st.write("Shop keepers and customers sign in here. We will take you to the right place.")
        problem = st.session_state.pop("google_error", None)
        if problem:
            st.error(problem)
        with st.container(key="card"):
            if st.session_state.get("verify"):
                _verify_form()
                return
            st.radio("I am a", ["Customer", "Shop keeper"], horizontal=True, key="who")
            role = "keeper" if st.session_state["who"] == "Shop keeper" else "customer"
            signing_up = st.session_state["auth"] == "Sign Up"
            st.subheader(f"Create your {'shop keeper' if role == 'keeper' else 'customer'} account" if signing_up
                         else "Welcome back")
            st.segmented_control("Account", ["Login", "Sign Up"], key="auth_pick",
                                 label_visibility="collapsed",
                                 on_change=lambda: _set("auth", st.session_state["auth_pick"] or st.session_state["auth"]))
            if signing_up:
                _signup_form(add_user, role)
            else:
                _login_form(login_user, role)
            _google_button(role)


def _begin_verification(user: dict, email: str = "") -> None:
    """Send the person to the 'check your email' step. If we already know their email, the code goes out now."""
    pending = {"username": user["username"], "role": user["role"], "name": user["name"], "email": ""}
    if email:
        _send_code(pending, email)
    st.session_state["verify"] = pending
    st.rerun()


def _send_code(pending: dict, email: str) -> None:
    result = verification.issue_otp(pending["username"], email)
    if EMAIL_RULE.match(email.strip()):
        pending["email"] = email.strip().lower()
    pending["notice"] = ("success" if result["ok"] else "error", result["message"])
    pending["dev_code"] = result.get("dev_code")


def _verify_form() -> None:
    pending = st.session_state["verify"]
    st.subheader("Confirm your email")
    kind, text = pending.pop("notice", (None, ""))
    if text:
        (st.success if kind == "success" else st.error)(text)
    if pending.get("dev_code"):
        st.warning(f"Test mode: email is switched off, so your code is **{pending['dev_code']}**.")
    if not pending.get("email"):
        st.write("This is your first sign-in. Add your email address and we will send you a code to confirm it.")
        with st.form("verify_email"):
            email = st.text_input("Email address", placeholder="you@example.com")
            if st.form_submit_button("Send code →", width="stretch"):
                _send_code(pending, email)
                st.rerun()
    else:
        st.write(f"Enter the 6-digit code we sent to **{verification.mask_email(pending['email'])}**. "
                 "It works for 10 minutes.")
        with st.form("verify_code"):
            code = st.text_input("Verification code", max_chars=6, placeholder="••••••")
            if st.form_submit_button("Verify and continue →", width="stretch"):
                if not code.strip():
                    st.warning("Please enter the 6-digit code.")
                else:
                    ok, message = verification.check_otp(pending["username"], code)
                    if ok:
                        st.session_state.pop("verify", None)
                        st.session_state.update(logged_in=True, username=pending["username"], role=pending["role"],
                                                name=pending["name"])
                        st.rerun()
                    else:
                        st.error(message)
        again, other = st.columns(2)
        if again.button("Resend code", width="stretch"):
            _send_code(pending, pending["email"])
            st.rerun()
        if other.button("Use another email", width="stretch"):
            pending.update(email="", dev_code=None)
            st.rerun()
    st.button("← Back to login", type="tertiary", on_click=lambda: st.session_state.pop("verify", None))


def _google_button(role: str) -> None:
    if role == "keeper":
        st.caption("Shop keepers sign in with their username and password.")
        return
    st.markdown('<div class="or-line">or</div>', unsafe_allow_html=True)
    if st.button("Continue with Google", key="google_btn", width="stretch"):
        if google_auth.configured():
            st.login("google")
        else:
            st.warning("Google sign-in isn't set up yet. The administrator needs to add the Google keys (see the README).")


def _login_form(login_user, role: str) -> None:
    with st.form("login_form"):
        name = st.text_input("Username", placeholder="Your username or customer ID")
        password = st.text_input("Password", type="password", placeholder="Your password")
        if st.form_submit_button("Sign in →", width="stretch"):
            if not name or not password:
                st.warning("Please enter your username and password.")
            else:
                user = login_user(name, password)
                if not user:
                    st.error("That username and password don't match. Please try again.")
                elif user["role"] != role:
                    st.error("This is a shop keeper account. Please choose \u201cShop keeper\u201d above." if user["role"] == "keeper"
                             else "This is a customer account. Please choose \u201cCustomer\u201d above.")
                elif not user.get("verified", True):
                    _begin_verification(user, user.get("email", ""))   # first sign-in: confirm the email
                else:
                    st.session_state.update(logged_in=True, username=user["username"], role=user["role"],
                                            name=user["name"])
                    st.rerun()
    with st.popover("Forgot password?", type="tertiary"):
        st.write("Passwords are reset for you. Customers: ask the shop. Shop keepers: ask the administrator. "
                 "If you signed up with Google, just use Continue with Google.")
    st.button("New customer? Create an account", type="tertiary", on_click=_set, args=("auth", "Sign Up"))


def _signup_form(add_user, role: str) -> None:
    with st.form("signup_form"):
        name = st.text_input("Choose a username", placeholder="3 to 30 letters, numbers, . - _")
        email = st.text_input("Email address", placeholder="We will send you a code to confirm it")
        owner_code = (st.text_input("Shop code", type="password", placeholder="Given to you by the shop owner")
                      if role == "keeper" else "")
        password = st.text_input("Choose a password", type="password", placeholder="At least 8 characters")
        confirm = st.text_input("Confirm password", type="password")
        if st.form_submit_button("Create account →", width="stretch"):
            if not name or not email or not password or (role == "keeper" and not owner_code):
                st.warning("Please fill in every field.")
            elif not EMAIL_RULE.match(email.strip()):
                st.error("That email address doesn't look right.")
            elif password != confirm:
                st.error("The two passwords are different.")
            else:
                ok, message = add_user(name, password, email, role, owner_code)
                if ok:
                    _begin_verification({"username": name.strip(), "role": role, "name": name.strip()}, email)
                else:
                    st.error(message)
    st.caption("Only people who know the shop code can create a shop keeper account." if role == "keeper"
               else "Shopping with us? Customer accounts are free. Shop owners: choose \u201cShop keeper\u201d above.")
