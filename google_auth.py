"""Continue with Google, using Streamlit's built-in OpenID Connect login (st.login / st.user / st.logout).

Google has already confirmed the person's email, so no one-time code is needed for this route.
"""
import streamlit as st

import auth


def configured() -> bool:
    """True when .streamlit/secrets.toml has an [auth.google] section."""
    try:
        return "google" in st.secrets["auth"]
    except Exception:
        return False


def claims() -> dict | None:
    """What Google told us about the signed-in person (email, name ...), or None when not signed in."""
    try:
        if not st.user.is_logged_in:
            return None
        return dict(st.user)
    except Exception:
        return None


def finish_sign_in() -> None:
    """Call near the top of app.py. When the person has just come back from Google, sign them in here."""
    if st.session_state.get("logged_in"):
        return
    data = claims()
    if data is None:
        return
    email = str(data.get("email", "")).strip().lower()
    if not email or str(data.get("email_verified", "")).lower() != "true":
        st.session_state["google_error"] = "Google did not confirm that email address, so we could not sign you in."
        st.logout()
        return
    import shop  # imported here so the login page loads without the shop code
    user = auth.google_account(email, str(data.get("name") or ""), reserved=shop.customers_with_purchases())
    if user is None:
        st.session_state["google_error"] = ("That email belongs to a shop keeper account. Choose \u201cShop keeper\u201d "
                                            "and sign in with your username and password.")
        st.logout()
        return
    st.session_state.update(logged_in=True, username=user["username"], role=user["role"], name=user["name"])


def sign_out(**reset) -> None:
    """Log out of the app, and out of Google too, so the next visit does not sign straight back in."""
    st.session_state.update(logged_in=False, username="", role="", name="", **reset)
    st.session_state.pop("verify", None)
    if claims() is not None:
        st.logout()
    else:
        st.rerun()
