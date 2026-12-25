"""
auth.py
Signup, login and guest access, built on database.py.

- Passwords are hashed with bcrypt.
- A login lasts for the current browser session.
- There is no password reset. The old one only checked a username and email,
  so anyone who knew both could take over an account. A safe reset needs to
  send a link by email, and this app has no email service.
"""

from __future__ import annotations
import re
import secrets
import bcrypt
import streamlit as st

import database as db

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def sign_up(username: str, email: str, password: str) -> tuple[bool, str]:
    """Returns (success, message)."""
    username = username.strip()
    email = email.strip().lower()

    if not USERNAME_RE.match(username):
        return False, "Username must be 3-20 characters: letters, numbers, or underscores only."
    if username.lower().startswith("guest_"):
        return False, "Usernames can't start with guest_."
    if not EMAIL_RE.match(email):
        return False, "Please enter a valid email address."
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    if len(password.encode("utf-8")) > 72:
        return False, "Password is too long. bcrypt accepts up to 72 bytes."

    if db.get_user_by_username(username):
        return False, "That username is already taken."
    if db.get_user_by_email(email):
        return False, "An account with that email already exists."

    user = db.create_user(username, email, _hash_password(password))
    if user is None:
        return False, "Something went wrong creating your account. Please try again."
    return True, "Account created! You can log in now."


def _start_session(user: dict) -> None:
    st.session_state["auth_user"] = {
        "id": user["id"],
        "username": user["username"],
        "disclaimer_accepted": bool(user["disclaimer_accepted"]),
    }


def continue_as_guest() -> None:
    """Create a throwaway account so visitors can try Learn without signing up.
    "!" is not a valid bcrypt hash, so nobody can log in to it later."""
    name = f"guest_{secrets.token_hex(5)}"
    _start_session(db.create_user(name, f"{name}@guest.invalid", "!"))


def log_in(username_or_email: str, password: str) -> tuple[bool, str]:
    identifier = username_or_email.strip()
    user = db.get_user_by_username(identifier) or db.get_user_by_email(identifier.lower())

    if user is None or not _verify_password(password, user["password_hash"]):
        return False, "Incorrect username/email or password."

    _start_session(user)
    return True, f"Welcome back, {user['username']}!"


def log_out() -> None:
    st.session_state["auth_user"] = None


def current_user() -> dict | None:
    return st.session_state.get("auth_user")
