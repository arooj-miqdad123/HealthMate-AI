"""Minimal, professional public landing page for HealthMate AI."""

from __future__ import annotations

from typing import Callable

import streamlit as st

from utils.config import APP_NAME, DISCLAIMER_TEXT
from utils.ui import (
    COLOR_BORDER,
    COLOR_FOREST,
    COLOR_SECONDARY,
    COLOR_TEXT,
    brand_logo_svg,
    hero_illustration_svg,
    render_footer,
    render_html,
)


def render_landing_page(navigate: Callable[[str], None]) -> None:
    """Render the minimal, healthcare-focused public landing page.

    Structure:
    1. Top navigation: Logo, Home, About, How It Works, Login, Register.
    2. Hero section: short headline, brief description, primary CTA, visual.
    3. Compact purpose section explaining what HealthMate AI does.
    4. Simple three-step overview of how the system works.
    5. Small footer with essential information and disclaimer.
    """
    # 1. Top Navigation Bar (Login & Register immediately visible at the top)
    nav_brand, nav_home, nav_about, nav_how, nav_login, nav_reg = st.columns(
        [2.7, 0.9, 0.95, 1.35, 1.0, 1.15], vertical_alignment="center"
    )
    with nav_brand:
        render_html(
            f"""
            <div class="hm-brand-row">
                {brand_logo_svg(34)}
                <span class="hm-brand-name">{APP_NAME}</span>
            </div>
            """
        )
    with nav_home:
        if st.button("Home", key="nav_home", use_container_width=True):
            navigate("landing")
    with nav_about:
        render_html(
            f'<div style="text-align:center;font-size:0.92rem;font-weight:600;">'
            f'<a href="#about" style="color:{COLOR_FOREST};text-decoration:none;">About</a></div>'
        )
    with nav_how:
        render_html(
            f'<div style="text-align:center;font-size:0.92rem;font-weight:600;">'
            f'<a href="#how-it-works" style="color:{COLOR_FOREST};text-decoration:none;">How It Works</a></div>'
        )
    with nav_login:
        if st.button("Login", key="nav_login", type="secondary", use_container_width=True):
            navigate("login")
    with nav_reg:
        if st.button("Register", key="nav_register", type="primary", use_container_width=True):
            navigate("register")

    render_html(
        f'<hr style="border:none;border-top:1px solid {COLOR_BORDER};margin:0.55rem 0 1.35rem 0;"/>'
    )

    # 2. Hero Section
    hero_left, hero_right = st.columns([1.25, 1.0], gap="large", vertical_alignment="center")
    with hero_left:
        render_html(
            """
            <div style="padding:0.4rem 0 0.8rem 0;">
                <h1 class="hm-hero-title">Your Health, Our Priority</h1>
                <p class="hm-hero-sub" style="max-width:540px;">
                    Structured symptom guidance and clear urgency awareness in one calm,
                    unified assessment report.
                </p>
            </div>
            """
        )
        cta_col, _ = st.columns([1.25, 2.2])
        with cta_col:
            if st.button("Get Started", key="hero_get_started", type="primary", use_container_width=True):
                navigate("register")
    with hero_right:
        render_html(f'<div style="max-width:420px;margin:0 auto;">{hero_illustration_svg()}</div>')

    # 3. Compact Purpose Section
    render_html('<div id="about"></div>')
    render_html(
        f"""
        <div class="hm-card" style="margin-top:1.35rem;padding:1.25rem 1.5rem;">
            <div style="font-size:0.76rem;font-weight:700;text-transform:uppercase;
                 letter-spacing:0.06em;color:{COLOR_SECONDARY};margin-bottom:0.25rem;">
                About HealthMate AI
            </div>
            <p style="color:{COLOR_TEXT};font-size:0.97rem;line-height:1.62;margin:0;">
                HealthMate AI helps individuals organize symptoms, recognize warning signs early,
                and receive safe, educational guidance before speaking with a healthcare professional.
                Completed reports can be saved with consent and downloaded as a PDF.
            </p>
        </div>
        """
    )

    # 4. Simple Three-Step Overview
    render_html('<div id="how-it-works"></div>')
    render_html(
        """
        <div class="hm-section-title" style="margin-top:1.2rem;margin-bottom:0.65rem;">
            How It Works
        </div>
        <div class="hm-feature-grid">
            <div class="hm-feature-card">
                <span class="hm-step-num">1</span>
                <div class="hm-feature-title">Enter Symptoms</div>
                <p class="hm-feature-text">
                    Share your age, symptoms, duration, and any relevant context.
                </p>
            </div>
            <div class="hm-feature-card">
                <span class="hm-step-num">2</span>
                <div class="hm-feature-title">Urgency Check</div>
                <p class="hm-feature-text">
                    Details are reviewed for warning signs to determine the right level of care.
                </p>
            </div>
            <div class="hm-feature-card">
                <span class="hm-step-num">3</span>
                <div class="hm-feature-title">Unified Report</div>
                <p class="hm-feature-text">
                    Receive clear next steps and precautions you can save or download as PDF.
                </p>
            </div>
        </div>
        """
    )

    # 5. Small Footer with Essential Info & Disclaimer
    render_footer(DISCLAIMER_TEXT)
