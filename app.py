"""HealthMate AI — Multi-Agent Healthcare Assistance Website.

Clean Streamlit entry point providing:
- Public landing page
- One common Login page with automatic backend role detection
- Patient Registration
- Protected Patient Dashboard, Assessment, History, PDF Reports, and Profile
- Protected Admin Dashboard, Patients, Records, Analytics, and Profile
"""

from __future__ import annotations

import uuid

import streamlit as st

from utils.auth import bootstrap_admin_from_env, get_current_user, get_redirect_page_for_role
from utils.config import APP_NAME, ROLE_ADMIN, ROLE_PATIENT
from utils.database import AuthorizationError, HealthMateDB
from utils.ui import inject_theme
from views.admin_views import render_admin_area
from views.auth_pages import render_login_page, render_register_page
from views.landing import render_landing_page
from views.patient_views import render_patient_area

PUBLIC_PAGES = {"landing", "login", "register"}
PATIENT_PAGES = {
    "patient_dashboard",
    "patient_assessment",
    "patient_history",
    "patient_profile",
}
ADMIN_PAGES = {
    "admin_overview",
    "admin_patients",
    "admin_records",
    "admin_analytics",
    "admin_profile",
}
ALL_PAGES = PUBLIC_PAGES | PATIENT_PAGES | ADMIN_PAGES


def _get_db() -> HealthMateDB:
    """Create a fresh lightweight SQLite handle honoring current env config."""
    db = HealthMateDB()
    bootstrap_admin_from_env(db)
    return db


def _record_session_visit(db: HealthMateDB) -> None:
    """Record one privacy-conscious anonymous visit per browser session."""
    if not st.session_state.get("_visit_recorded"):
        visitor_id = st.session_state.get("_visitor_id")
        if not visitor_id:
            visitor_id = uuid.uuid4().hex
            st.session_state["_visitor_id"] = visitor_id
        db.record_visit(visitor_id)
        st.session_state["_visit_recorded"] = True


def _get_requested_page() -> str:
    raw = st.query_params.get("page", "landing")
    if isinstance(raw, list):
        raw = raw[0] if raw else "landing"
    page = str(raw).strip().lower()
    return page if page in ALL_PAGES else "landing"


def _navigate(page: str) -> None:
    target = page if page in ALL_PAGES else "landing"
    st.query_params["page"] = target
    st.rerun()


def _logout(db: HealthMateDB) -> None:
    token = st.session_state.get("session_token")
    db.revoke_session(token)
    for key in list(st.session_state.keys()):
        if key not in {"_visitor_id", "_visit_recorded"}:
            del st.session_state[key]
    st.query_params["page"] = "login"
    st.rerun()


def _hide_sidebar_css() -> None:
    """Keep public pages clean and full-width without an empty sidebar rail."""
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"] { display: none; }
        button[data-testid="collapsedControl"] { display: none; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Run the HealthMate AI Streamlit web application."""
    st.set_page_config(
        page_title=f"{APP_NAME} – Healthcare Assistance",
        page_icon="🩺",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_theme()

    db = _get_db()
    _record_session_visit(db)

    requested_page = _get_requested_page()
    user = get_current_user(db, st.session_state.get("session_token"))

    # Clean stale session token if expired or deleted
    if user is None and "session_token" in st.session_state:
        st.session_state.pop("session_token", None)

    # Enforce strict server-side route protection & automatic role redirection
    if user is None:
        if requested_page in PATIENT_PAGES or requested_page in ADMIN_PAGES:
            st.query_params["page"] = "login"
            active_page = "login"
            st.warning("Please sign in to access that page.")
        else:
            active_page = requested_page
    else:
        role = user["role"]
        if requested_page in {"login", "register"}:
            active_page = get_redirect_page_for_role(role)
            st.query_params["page"] = active_page
        elif requested_page in ADMIN_PAGES and role != ROLE_ADMIN:
            # Patients can NEVER access the Admin Dashboard, even via direct URL.
            active_page = "patient_dashboard"
            st.query_params["page"] = active_page
            st.error("Access denied. You do not have permission to view administrator pages.")
        elif requested_page in PATIENT_PAGES and role != ROLE_PATIENT:
            active_page = "admin_overview"
            st.query_params["page"] = active_page
        elif requested_page == "landing":
            active_page = "landing"
        else:
            active_page = requested_page

    # Dispatch active view
    try:
        if active_page in PUBLIC_PAGES:
            _hide_sidebar_css()
            if active_page == "login":
                render_login_page(db, _navigate)
            elif active_page == "register":
                render_register_page(db, _navigate)
            else:
                render_landing_page(_navigate)
        elif active_page in ADMIN_PAGES:
            render_admin_area(db, active_page, _navigate, lambda: _logout(db))
        elif active_page in PATIENT_PAGES:
            render_patient_area(db, active_page, _navigate, lambda: _logout(db))
    except AuthorizationError:
        st.query_params["page"] = "login"
        st.error("Your session is not authorized for this page. Please sign in again.")
        _hide_sidebar_css()
        render_login_page(db, _navigate)


if __name__ == "__main__":
    main()
