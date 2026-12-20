"""Common login page (automatic backend role detection) and patient registration."""

from __future__ import annotations

from typing import Callable

import streamlit as st

from utils.auth import authenticate_user, get_redirect_page_for_role, register_patient
from utils.config import APP_NAME, DISCLAIMER_TEXT
from utils.database import HealthMateDB
from utils.ui import brand_logo_svg, render_footer, render_html


def _render_auth_topbar(navigate: Callable[[str], None]) -> None:
    col_brand, _, col_home = st.columns([2.5, 2.0, 1.1], vertical_alignment="center")
    with col_brand:
        render_html(
            f'<div class="hm-brand-row">{brand_logo_svg(32)}'
            f'<span class="hm-brand-name">{APP_NAME}</span></div>'
        )
    with col_home:
        if st.button("Back to Home", key="auth_back_home", use_container_width=True):
            navigate("landing")


def render_login_page(
    db: HealthMateDB,
    navigate: Callable[[str], None],
    on_login_success: Callable[[str], None] | None = None,
) -> None:
    """Render the SINGLE common login page for all users.

    Contains ONLY Email Address, Password, Login button, and Register link.
    No role selection interface is displayed anywhere on this page.
    """
    _render_auth_topbar(navigate)

    _, center, _ = st.columns([1, 1.7, 1])
    with center:
        render_html(
            f"""
            <div class="hm-auth-header" style="margin-top:1.4rem;">
                {brand_logo_svg(44)}
                <h1 class="hm-auth-title">Welcome Back</h1>
                <p class="hm-auth-sub">Sign in to your {APP_NAME} account to continue.</p>
            </div>
            """
        )

        with st.container(border=True):
            with st.form("common_login_form", clear_on_submit=False):
                email = st.text_input(
                    "Email Address",
                    placeholder="you@example.com",
                    key="login_email",
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                    key="login_password",
                )
                submitted = st.form_submit_button(
                    "Login",
                    type="primary",
                    use_container_width=True,
                )

            if submitted:
                ok, message, raw_token, user = authenticate_user(db, email, password)
                if ok and raw_token and user:
                    st.session_state["session_token"] = raw_token
                    st.session_state.pop("pending_assessment_report", None)
                    st.session_state.pop("selected_report_id", None)
                    st.session_state.pop("clarification_state", None)
                    if on_login_success is not None:
                        on_login_success(raw_token)
                    target = get_redirect_page_for_role(user["role"])
                    navigate(target)
                else:
                    st.error(message)

            st.markdown("---")
            st.markdown(
                "<div style='text-align:center;font-size:0.92rem;color:#718477;'>"
                "New to HealthMate AI?</div>",
                unsafe_allow_html=True,
            )
            if st.button("Register for an Account", key="login_to_register", use_container_width=True):
                navigate("register")

    render_footer(DISCLAIMER_TEXT)


def render_register_page(db: HealthMateDB, navigate: Callable[[str], None]) -> None:
    """Render public patient registration (always creates PATIENT role)."""
    _render_auth_topbar(navigate)

    _, center, _ = st.columns([1, 1.85, 1])
    with center:
        render_html(
            f"""
            <div class="hm-auth-header" style="margin-top:1rem;">
                {brand_logo_svg(44)}
                <h1 class="hm-auth-title">Create Your Account</h1>
                <p class="hm-auth-sub">Register to start assessments and manage your history.</p>
            </div>
            """
        )

        with st.container(border=True):
            with st.form("patient_register_form", clear_on_submit=False):
                full_name = st.text_input(
                    "Full Name",
                    placeholder="Enter your full name",
                    key="reg_full_name",
                )
                email = st.text_input(
                    "Email Address",
                    placeholder="you@example.com",
                    key="reg_email",
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Min 8 chars, include a letter and number",
                    key="reg_password",
                )
                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password",
                    placeholder="Re-enter your password",
                    key="reg_confirm_password",
                )
                submitted = st.form_submit_button(
                    "Create Account",
                    type="primary",
                    use_container_width=True,
                )

            if submitted:
                ok, errors, _user = register_patient(
                    db=db,
                    full_name=full_name,
                    email=email,
                    password=password,
                    confirm_password=confirm_password,
                )
                if ok:
                    st.success(
                        "Your account has been created successfully. Please sign in using the Login page."
                    )
                else:
                    for err in errors:
                        st.error(err)

            st.markdown("---")
            st.markdown(
                "<div style='text-align:center;font-size:0.92rem;color:#718477;'>"
                "Already have an account?</div>",
                unsafe_allow_html=True,
            )
            if st.button("Go to Login", key="register_to_login", use_container_width=True):
                navigate("login")

    render_footer(DISCLAIMER_TEXT)
