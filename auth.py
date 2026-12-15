"""Accounts and roles: every user is either a shop keeper or a customer.

Sign-in methods: username + password (the email must be confirmed with a one-time code the first time),
or "Continue with Google" (Google has already confirmed the email).
"""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import sys

DB_PATH = "users.db"
ROLES = ("keeper", "customer")
USERNAME_RULE = re.compile(r"^[A-Za-z0-9._-]{3,30}$")
EMAIL_RULE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
MIN_PASSWORD = 8
_ROUNDS = 200_000


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_users() -> None:
    """Create the users table, or upgrade an older one in place."""
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY, password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer', full_name TEXT DEFAULT '')""")
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
        if "role" not in columns:
            # Everyone who already had an account used the analytics dashboard, so they become keepers.
            conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'keeper'")
        if "full_name" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN full_name TEXT DEFAULT ''")
        if "email" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")
        if "provider" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN provider TEXT NOT NULL DEFAULT 'password'")
        if "verified" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN verified INTEGER NOT NULL DEFAULT 0")
            # Accounts that existed before email checks keep working exactly as they did.
            conn.execute("UPDATE users SET verified = 1")
        # one confirmed email can belong to only one account
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email ON users (lower(email)) "
                     "WHERE email <> '' AND verified = 1")
        conn.execute("""CREATE TABLE IF NOT EXISTS email_otps (
            username TEXT PRIMARY KEY, email TEXT NOT NULL, code_hash TEXT NOT NULL, salt TEXT NOT NULL,
            expires_at INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, last_sent INTEGER NOT NULL)""")


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), _ROUNDS).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith("pbkdf2$"):
        salt = stored.split("$")[1]
        return hmac.compare_digest(hash_password(password, salt), stored)
    # Accounts made by the first version used unsalted SHA-256; they are upgraded at next login.
    return hmac.compare_digest(hashlib.sha256(password.encode()).hexdigest(), stored)


def validate(username: str, password: str) -> str | None:
    """Return a friendly problem description, or None when both are acceptable."""
    if not USERNAME_RULE.match(username):
        return "Usernames need 3 to 30 characters: letters, numbers, dots, dashes or underscores."
    if len(password) < MIN_PASSWORD:
        return f"Passwords need at least {MIN_PASSWORD} characters."
    return None


def _email_in_use(conn: sqlite3.Connection, email: str, except_user: str = "") -> bool:
    return conn.execute("SELECT 1 FROM users WHERE lower(email) = ? AND verified = 1 AND username <> ?",
                        (email.lower(), except_user)).fetchone() is not None


def add_user(username: str, password: str, role: str = "customer", full_name: str = "",
             email: str = "", verified: bool = False) -> tuple[bool, str]:
    """New accounts start unverified: their email is confirmed with a one-time code at first sign-in.
    Pass verified=True only for accounts the administrator creates directly."""
    username, email = username.strip(), email.strip().lower()
    if role not in ROLES:
        return False, "Unknown role."
    problem = validate(username, password)
    if problem:
        return False, problem
    if email and not EMAIL_RULE.match(email):
        return False, "That email address doesn't look right."
    try:
        with connect() as conn:
            if email and _email_in_use(conn, email):
                return False, "That email is already registered. Try logging in, or continue with Google."
            conn.execute("INSERT INTO users (username, password, role, full_name, email, verified) "
                         "VALUES (?, ?, ?, ?, ?, ?)",
                         (username, hash_password(password), role, full_name.strip(), email, int(verified)))
    except sqlite3.IntegrityError:
        return False, "That username is already taken."
    return True, "Account created."


def login_user(username: str, password: str) -> dict | None:
    """Return {'username', 'role', 'name', 'email', 'verified'} when the credentials are right."""
    with connect() as conn:
        row = conn.execute("SELECT username, password, role, full_name, email, verified FROM users "
                           "WHERE username = ?", (username.strip(),)).fetchone()
        if not row or not verify_password(password, row[1]):
            return None
        if not row[1].startswith("pbkdf2$"):
            conn.execute("UPDATE users SET password = ? WHERE username = ?", (hash_password(password), row[0]))
    return {"username": row[0], "role": row[2], "name": row[3] or row[0], "email": row[4],
            "verified": bool(row[5])}


def mark_verified(username: str, email: str) -> tuple[bool, str]:
    """Called once the one-time code was right: remember the email and let the person in."""
    try:
        with connect() as conn:
            conn.execute("UPDATE users SET email = ?, verified = 1 WHERE username = ?", (email.lower(), username))
    except sqlite3.IntegrityError:
        return False, "That email is already used by another account."
    return True, "Email verified."


def google_account(email: str, name: str = "", reserved=()) -> dict | None:
    """Google is for customers only. An existing customer with that confirmed email is used; otherwise a new
    customer account is made (never a customer ID that already has purchases, listed in `reserved`).
    Returns None when the email belongs to a shop keeper, who must sign in with username and password."""
    email = email.strip().lower()
    with connect() as conn:
        row = conn.execute("SELECT username, role, full_name FROM users WHERE lower(email) = ? AND verified = 1",
                           (email,)).fetchone()
        if row and row[1] != "customer":
            return None
        if row:
            return {"username": row[0], "role": row[1], "name": row[2] or row[0], "email": email, "verified": True}
        base = re.sub(r"[^A-Za-z0-9._-]", "", email.split("@")[0])[:24]
        if len(base) < 3:
            base = (base + "user")[:8]
        taken = {r[0].lower() for r in conn.execute("SELECT username FROM users")} | {str(r).lower() for r in reserved}
        username = base
        while username.lower() in taken:
            username = f"{base}{secrets.randbelow(9000) + 1000}"
        conn.execute("INSERT INTO users (username, password, role, full_name, email, provider, verified) "
                     "VALUES (?, ?, 'customer', ?, ?, 'google', 1)",
                     (username, hash_password(secrets.token_urlsafe(32)), name.strip(), email))
    return {"username": username, "role": "customer", "name": name.strip() or username, "email": email,
            "verified": True}


def owner_code() -> str:
    """The shop code a person must know to create a shop keeper account. It lives in
    .streamlit/secrets.toml under [shop] keeper_code (or the KEEPER_CODE environment variable)."""
    try:
        import streamlit as st
        value = st.secrets["shop"].get("keeper_code")
    except Exception:
        value = None
    return str(value or os.environ.get("KEEPER_CODE", "")).strip()


def check_owner_code(code: str) -> tuple[bool, str]:
    expected = owner_code()
    if len(expected) < 8:
        return False, ("Shop keeper sign-up is switched off until the shop owner sets a shop code "
                       "of at least 8 characters (see the README).")
    if not hmac.compare_digest(code.strip().encode(), expected.encode()):
        return False, "That shop code is not right."
    return True, ""


def list_customers() -> list[tuple[str, str]]:
    """(username, full name) of every registered customer."""
    with connect() as conn:
        return conn.execute("SELECT username, COALESCE(full_name, '') FROM users WHERE role = 'customer' "
                            "ORDER BY username").fetchall()


if __name__ == "__main__":
    # python auth.py create-keeper <username> <password> [email]
    init_users()
    if len(sys.argv) in (4, 5) and sys.argv[1] == "create-keeper":
        print(add_user(sys.argv[2], sys.argv[3], "keeper", email=sys.argv[4] if len(sys.argv) == 5 else "",
                       verified=True)[1])
    else:
        print("Usage: python auth.py create-keeper <username> <password> [email]")
