"""Customer Analytics & Segmentation. Run: streamlit run app.py

Shop keepers see the analytics dashboard and shop manager; customers see only their own portal.
"""
import streamlit as st

import shop
from auth import add_user, check_owner_code, init_users, login_user
from customer import render_customer_portal
from dashboard import render_dashboard
from google_auth import finish_sign_in
from ui import login_page

st.set_page_config(page_title="Customer Analytics & Segmentation", page_icon=":bar_chart:", layout="wide")


def sign_up(username: str, password: str, email: str = "", role: str = "customer", owner_code: str = "") -> tuple[bool, str]:
    """Self sign-up. Customers can always join. A shop keeper account needs the shop code only the owner knows."""
    if role == "keeper":
        tries = st.session_state.get("code_tries", 0)
        if tries >= 5:
            return False, "Too many wrong shop codes. Please try again later."
        ok, problem = check_owner_code(owner_code)
        if not ok:
            st.session_state["code_tries"] = tries + 1
            return False, problem
        return add_user(username, password, role="keeper", email=email)
    if username.strip() in shop.customers_with_purchases():
        return False, ("That ID already has purchase history. Please ask the shop to create your login, "
                       "or choose a different username.")
    return add_user(username, password, role="customer", email=email)


init_users()
shop.init_shop()
st.session_state.setdefault("logged_in", False)
finish_sign_in()  # signs the person in when they come back from "Continue with Google"

if not st.session_state["logged_in"]:
    login_page(login_user, sign_up)
elif st.session_state.get("role") == "keeper":
    render_dashboard()
elif st.session_state.get("role") == "customer":
    render_customer_portal({"username": st.session_state["username"], "name": st.session_state.get("name", "")})
else:
    st.session_state["logged_in"] = False
    st.rerun()
