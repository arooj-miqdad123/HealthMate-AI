"""Shared Sage Green / Ivory / Forest Green design system & UI components."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any

import streamlit as st

from utils.config import APP_NAME
from utils.pdf_report import generate_report_pdf

# Approved Colour Palette
COLOR_IVORY = "#F5F4EC"
COLOR_FOREST = "#355747"
COLOR_SAGE = "#A8B8A0"
COLOR_WHITE = "#FFFFFF"
COLOR_TEXT = "#26352D"
COLOR_SECONDARY = "#718477"
COLOR_BORDER = "#DCE4DA"
COLOR_EMERGENCY = "#B83232"
COLOR_AMBER = "#A66B20"
COLOR_GENERAL = "#355747"

THEME_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {{
    font-family: "Plus Jakarta Sans", "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    color: {COLOR_TEXT};
}}

.stApp {{
    background-color: {COLOR_IVORY};
}}

.block-container {{
    max-width: 1120px;
    padding-top: 1.25rem;
    padding-bottom: 2.5rem;
}}

/* Hide Streamlit default chrome & deploy button from website visitors */
#MainMenu,
[data-testid="stMainMenu"],
[data-testid="stAppDeployButton"],
.stAppDeployButton,
[data-testid="stDeployButton"],
.stDeployButton,
footer {{
    display: none !important;
    visibility: hidden !important;
}}
header[data-testid="stHeader"] {{
    background: rgba(245, 244, 236, 0.92);
    border-bottom: 1px solid {COLOR_BORDER};
}}

/* Sidebar */
section[data-testid="stSidebar"] {{
    background-color: {COLOR_WHITE};
    border-right: 1px solid {COLOR_BORDER};
}}
section[data-testid="stSidebar"] .stMarkdown h2,
section[data-testid="stSidebar"] .stMarkdown h3,
section[data-testid="stSidebar"] .stMarkdown h4 {{
    color: {COLOR_FOREST};
}}

/* Typography & headings */
h1, h2, h3, h4, h5, h6 {{
    color: {COLOR_FOREST} !important;
    letter-spacing: -0.015em;
}}
p, li, label, span {{
    color: {COLOR_TEXT};
}}
.stCaption, [data-testid="stCaptionContainer"] p {{
    color: {COLOR_SECONDARY} !important;
}}

/* Primary & Secondary Buttons */
div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"],
div.stDownloadButton > button[kind="primary"] {{
    background-color: {COLOR_FOREST};
    color: {COLOR_WHITE};
    border: 1px solid {COLOR_FOREST};
    border-radius: 10px;
    font-weight: 600;
    padding: 0.55rem 1.2rem;
    transition: background-color 0.15s ease, transform 0.1s ease;
}}
div.stButton > button[kind="primary"]:hover,
div.stFormSubmitButton > button[kind="primary"]:hover,
div.stDownloadButton > button[kind="primary"]:hover {{
    background-color: #294538;
    border-color: #294538;
    color: {COLOR_WHITE};
}}
div.stButton > button[kind="primary"] p,
div.stFormSubmitButton > button[kind="primary"] p,
div.stDownloadButton > button[kind="primary"] p {{
    color: {COLOR_WHITE} !important;
}}

div.stButton > button[kind="secondary"],
div.stFormSubmitButton > button[kind="secondary"],
div.stDownloadButton > button[kind="secondary"] {{
    background-color: {COLOR_WHITE};
    color: {COLOR_FOREST};
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
    font-weight: 600;
    padding: 0.5rem 1rem;
    transition: border-color 0.15s ease, background-color 0.15s ease;
}}
div.stButton > button[kind="secondary"]:hover,
div.stFormSubmitButton > button[kind="secondary"]:hover,
div.stDownloadButton > button[kind="secondary"]:hover {{
    background-color: #EDF1EC;
    border-color: {COLOR_SAGE};
    color: {COLOR_FOREST};
}}
div.stButton > button[kind="secondary"] p,
div.stFormSubmitButton > button[kind="secondary"] p,
div.stDownloadButton > button[kind="secondary"] p {{
    color: {COLOR_FOREST} !important;
}}

/* Inputs */
div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stTextArea"] textarea,
div[data-testid="stSelectbox"] > div > div {{
    background-color: {COLOR_WHITE} !important;
    color: {COLOR_TEXT} !important;
    border: 1px solid {COLOR_BORDER} !important;
    border-radius: 10px !important;
}}
div[data-testid="stTextInput"] input:focus,
div[data-testid="stNumberInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {{
    border-color: {COLOR_FOREST} !important;
    box-shadow: 0 0 0 2px rgba(53, 87, 71, 0.15) !important;
}}
div[data-testid="stTextInput"] label,
div[data-testid="stNumberInput"] label,
div[data-testid="stTextArea"] label,
div[data-testid="stSelectbox"] label,
div[data-testid="stDateInput"] label {{
    color: {COLOR_TEXT} !important;
    font-weight: 600 !important;
}}

/* Bordered containers */
div[data-testid="stVerticalBlockBorderWrapper"] {{
    background-color: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 16px;
    padding: 0.25rem;
}}

/* Reusable Cards */
.hm-card {{
    background: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 16px;
    padding: 1.4rem 1.55rem;
    margin-bottom: 1.1rem;
    box-shadow: 0 2px 10px rgba(38, 53, 45, 0.04);
}}
.hm-card-soft {{
    background: #FAF9F4;
    border: 1px solid {COLOR_BORDER};
    border-radius: 14px;
    padding: 1.15rem 1.3rem;
    margin-bottom: 0.9rem;
}}
.hm-brand-row {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
}}
.hm-brand-name {{
    font-size: 1.2rem;
    font-weight: 800;
    color: {COLOR_FOREST};
    letter-spacing: -0.02em;
    margin: 0;
}}
.hm-hero {{
    background: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 20px;
    padding: 2.3rem 2.4rem;
    margin: 0.75rem 0 1.4rem 0;
    box-shadow: 0 4px 20px rgba(38, 53, 45, 0.05);
}}
.hm-hero-eyebrow {{
    display: inline-block;
    background: #EDF1EC;
    color: {COLOR_FOREST};
    border: 1px solid {COLOR_BORDER};
    border-radius: 999px;
    padding: 0.28rem 0.85rem;
    font-size: 0.8rem;
    font-weight: 700;
    margin-bottom: 0.9rem;
}}
.hm-hero-title {{
    font-size: 2.45rem;
    font-weight: 800;
    color: {COLOR_FOREST};
    line-height: 1.12;
    margin: 0 0 0.85rem 0;
    letter-spacing: -0.03em;
}}
.hm-hero-sub {{
    font-size: 1.06rem;
    color: {COLOR_SECONDARY};
    line-height: 1.62;
    margin: 0;
}}
.hm-section-title {{
    font-size: 1.55rem;
    font-weight: 800;
    color: {COLOR_FOREST};
    margin: 1.6rem 0 0.35rem 0;
}}
.hm-section-sub {{
    font-size: 0.97rem;
    color: {COLOR_SECONDARY};
    margin: 0 0 1rem 0;
    line-height: 1.55;
}}
.hm-feature-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 1rem;
    margin-bottom: 1.1rem;
}}
.hm-feature-card {{
    background: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-top: 4px solid {COLOR_SAGE};
    border-radius: 14px;
    padding: 1.15rem 1.2rem;
    height: 100%;
}}
.hm-feature-title {{
    font-size: 1rem;
    font-weight: 700;
    color: {COLOR_FOREST};
    margin: 0.35rem 0 0.4rem 0;
}}
.hm-feature-text {{
    font-size: 0.91rem;
    color: {COLOR_SECONDARY};
    line-height: 1.55;
    margin: 0;
}}
.hm-step-num {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    border-radius: 999px;
    background: {COLOR_FOREST};
    color: {COLOR_WHITE};
    font-size: 0.85rem;
    font-weight: 700;
}}

/* Stat / KPI Cards */
.hm-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 0.9rem;
    margin-bottom: 1.1rem;
}}
.hm-kpi {{
    background: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 14px;
    padding: 1.05rem 1.2rem;
    box-shadow: 0 2px 8px rgba(38, 53, 45, 0.03);
}}
.hm-kpi-label {{
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: {COLOR_SECONDARY};
    margin-bottom: 0.3rem;
}}
.hm-kpi-value {{
    font-size: 1.75rem;
    font-weight: 800;
    color: {COLOR_FOREST};
    line-height: 1.15;
}}
.hm-kpi-sub {{
    font-size: 0.82rem;
    color: {COLOR_SECONDARY};
    margin-top: 0.25rem;
}}
.hm-kpi-emergency .hm-kpi-value {{ color: {COLOR_EMERGENCY}; }}
.hm-kpi-amber .hm-kpi-value {{ color: {COLOR_AMBER}; }}

/* Pills / Badges */
.hm-pill {{
    display: inline-block;
    padding: 0.24rem 0.72rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.02em;
}}
.hm-pill-emergency {{
    background: #FDECEC;
    color: {COLOR_EMERGENCY};
    border: 1px solid #F2B8B8;
}}
.hm-pill-consultation {{
    background: #FDF5E8;
    color: {COLOR_AMBER};
    border: 1px solid #EBD0A4;
}}
.hm-pill-general {{
    background: #ECF2EE;
    color: {COLOR_GENERAL};
    border: 1px solid #BFCFC2;
}}

/* Chips */
.hm-chips {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin-top: 0.35rem;
}}
.hm-chip {{
    background: #EDF1EC;
    color: {COLOR_FOREST};
    border: 1px solid {COLOR_BORDER};
    border-radius: 999px;
    padding: 0.22rem 0.7rem;
    font-size: 0.84rem;
    font-weight: 600;
}}

/* Unified Report */
.hm-report-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.75rem;
    padding-bottom: 0.85rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid {COLOR_BORDER};
}}
.hm-report-banner-emergency {{
    background: #FDF2F2;
    border: 2px solid {COLOR_EMERGENCY};
    border-left: 8px solid {COLOR_EMERGENCY};
    border-radius: 14px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 1rem;
}}
.hm-report-banner-consultation {{
    background: #FDF8EE;
    border: 1.5px solid {COLOR_AMBER};
    border-left: 7px solid {COLOR_AMBER};
    border-radius: 14px;
    padding: 1.15rem 1.35rem;
    margin-bottom: 1rem;
}}
.hm-report-banner-general {{
    background: #F4F7F3;
    border: 1.5px solid {COLOR_SAGE};
    border-left: 7px solid {COLOR_FOREST};
    border-radius: 14px;
    padding: 1.15rem 1.35rem;
    margin-bottom: 1rem;
}}
.hm-info-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 0.8rem;
    margin: 0.75rem 0 1rem 0;
}}
.hm-info-box {{
    background: {COLOR_IVORY};
    border: 1px solid {COLOR_BORDER};
    border-radius: 12px;
    padding: 0.75rem 0.9rem;
}}
.hm-info-label {{
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: {COLOR_SECONDARY};
    margin-bottom: 0.22rem;
}}
.hm-info-value {{
    font-size: 0.96rem;
    font-weight: 600;
    color: {COLOR_TEXT};
}}
.hm-section-head {{
    font-size: 1.05rem;
    font-weight: 800;
    color: {COLOR_FOREST};
    margin: 1rem 0 0.45rem 0;
    padding-bottom: 0.28rem;
    border-bottom: 1px solid {COLOR_BORDER};
}}
.hm-rec-list {{
    margin: 0.45rem 0 0.8rem 0;
    padding-left: 1.25rem;
    color: {COLOR_TEXT};
    line-height: 1.62;
}}
.hm-rec-list li {{
    margin-bottom: 0.35rem;
}}
.hm-action-box {{
    background: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-top: 0.65rem;
    font-size: 0.95rem;
    color: {COLOR_TEXT};
    line-height: 1.55;
}}
.hm-disclaimer-box {{
    background: {COLOR_IVORY};
    border: 1px solid {COLOR_BORDER};
    border-radius: 12px;
    padding: 0.95rem 1.15rem;
    margin-top: 1rem;
    font-size: 0.86rem;
    color: {COLOR_SECONDARY};
    line-height: 1.55;
}}
.hm-empty-state {{
    background: {COLOR_WHITE};
    border: 1px dashed {COLOR_SAGE};
    border-radius: 16px;
    padding: 2rem 1.5rem;
    text-align: center;
    margin: 1rem 0;
}}
.hm-footer {{
    margin-top: 1.5rem;
    padding: 0.95rem 1.25rem;
    background: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 12px;
    color: {COLOR_SECONDARY};
    font-size: 0.84rem;
    line-height: 1.5;
    text-align: center;
}}

/* Auth Card */
.hm-auth-header {{
    text-align: center;
    margin-bottom: 1.1rem;
}}
.hm-auth-title {{
    font-size: 1.65rem;
    font-weight: 800;
    color: {COLOR_FOREST};
    margin: 0.45rem 0 0.2rem 0;
}}
.hm-auth-sub {{
    font-size: 0.94rem;
    color: {COLOR_SECONDARY};
    margin: 0;
}}

@media (max-width: 700px) {{
    .hm-hero {{ padding: 1.4rem 1.25rem; }}
    .hm-hero-title {{ font-size: 1.8rem; }}
    .hm-card {{ padding: 1.1rem 1.15rem; }}
    .hm-kpi-value {{ font-size: 1.45rem; }}
}}
</style>
"""


def inject_theme() -> None:
    """Apply the approved Sage Green / Ivory / Forest Green theme CSS."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def render_html(markup: str) -> None:
    """Render HTML cleanly without blank lines or indentation turning tags into code."""
    cleaned = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def brand_logo_svg(size: int = 34) -> str:
    """Return a clean healthcare shield + medical cross SVG logo."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 40 40" fill="none" '
        'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f'<path d="M20 3L6 8.6V18.8C6 27.6 12.1 34.9 20 37.2C27.9 34.9 34 27.6 34 18.8V8.6L20 3Z" '
        f'fill="{COLOR_FOREST}" stroke="{COLOR_SAGE}" stroke-width="1.6" stroke-linejoin="round"/>'
        f'<rect x="17.2" y="12.5" width="5.6" height="14.5" rx="1.6" fill="{COLOR_IVORY}"/>'
        f'<rect x="12.7" y="17" width="14.6" height="5.6" rx="1.6" fill="{COLOR_IVORY}"/>'
        "</svg>"
    )


def hero_illustration_svg() -> str:
    """Return a tasteful, minimalist healthcare illustration in the approved palette."""
    return (
        '<svg viewBox="0 0 360 270" width="100%" xmlns="http://www.w3.org/2000/svg" '
        'role="img" aria-label="HealthMate AI assessment illustration">'
        f'<rect x="10" y="14" width="340" height="242" rx="22" fill="#EEF2EC" stroke="{COLOR_BORDER}" stroke-width="2"/>'
        f'<circle cx="290" cy="64" r="36" fill="{COLOR_SAGE}" fill-opacity="0.35"/>'
        f'<circle cx="62" cy="212" r="28" fill="{COLOR_SAGE}" fill-opacity="0.28"/>'
        f'<rect x="44" y="42" width="210" height="186" rx="16" fill="{COLOR_WHITE}" stroke="{COLOR_BORDER}" stroke-width="1.8"/>'
        f'<rect x="64" y="64" width="44" height="44" rx="12" fill="{COLOR_FOREST}"/>'
        f'<path d="M78 86H94M86 78V94" stroke="{COLOR_IVORY}" stroke-width="3.2" stroke-linecap="round"/>'
        f'<rect x="120" y="70" width="112" height="10" rx="5" fill="{COLOR_FOREST}" fill-opacity="0.88"/>'
        f'<rect x="120" y="88" width="76" height="8" rx="4" fill="{COLOR_SAGE}"/>'
        f'<rect x="64" y="128" width="170" height="12" rx="6" fill="#E8EEE6"/>'
        f'<rect x="64" y="128" width="132" height="12" rx="6" fill="{COLOR_SAGE}"/>'
        f'<rect x="64" y="152" width="170" height="10" rx="5" fill="#E8EEE6"/>'
        f'<rect x="64" y="172" width="144" height="10" rx="5" fill="#E8EEE6"/>'
        f'<rect x="64" y="196" width="96" height="18" rx="9" fill="#ECF2EE" stroke="{COLOR_SAGE}" stroke-width="1.2"/>'
        f'<circle cx="78" cy="205" r="4" fill="{COLOR_FOREST}"/>'
        f'<rect x="206" y="138" width="118" height="88" rx="16" fill="{COLOR_FOREST}"/>'
        f'<path d="M226 184L244 184L254 166L266 200L278 176L288 184L306 184" '
        f'fill="none" stroke="{COLOR_IVORY}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<rect x="226" y="154" width="60" height="7" rx="3.5" fill="{COLOR_SAGE}"/>'
        "</svg>"
    )


def format_display_date(iso_value: str | None) -> str:
    """Format an ISO timestamp into a clean human-readable date."""
    if not iso_value:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_value)
        return dt.strftime("%b %d, %Y · %I:%M %p")
    except Exception:
        return str(iso_value)[:16]


def urgency_pill_html(category: str) -> str:
    """Return a styled urgency badge pill."""
    if category == "EMERGENCY":
        cls = "hm-pill hm-pill-emergency"
    elif category == "NEEDS MEDICAL CONSULTATION":
        cls = "hm-pill hm-pill-consultation"
    else:
        cls = "hm-pill hm-pill-general"
    return f'<span class="{cls}">{html.escape(category)}</span>'


def render_footer(disclaimer_text: str) -> None:
    """Render the consistent product footer with medical disclaimer."""
    render_html(
        f"""
        <div class="hm-footer">
            <div style="font-weight:700;color:{COLOR_FOREST};margin-bottom:0.25rem;">
                {html.escape(APP_NAME)}
            </div>
            <div>{html.escape(disclaimer_text)}</div>
        </div>
        """
    )


def render_unified_report(
    report: dict[str, Any],
    assessment_id: int | None = None,
    show_pdf_download: bool = True,
    download_key: str = "download_pdf",
) -> None:
    """Render ONE unified, sanitized health assessment report card + PDF download."""
    patient = report.get("patient_information", {})
    assessment = report.get("health_assessment", {})
    guidance = report.get("healthcare_guidance", {})
    urgency = str(assessment.get("urgency_category", "GENERAL GUIDANCE"))

    if urgency == "EMERGENCY":
        banner_cls = "hm-report-banner-emergency"
        title_color = COLOR_EMERGENCY
        heading = "Immediate Emergency Assistance Recommended"
    elif urgency == "NEEDS MEDICAL CONSULTATION":
        banner_cls = "hm-report-banner-consultation"
        title_color = COLOR_AMBER
        heading = "Medical Consultation Recommended"
    else:
        banner_cls = "hm-report-banner-general"
        title_color = COLOR_FOREST
        heading = "General Healthcare Guidance"

    symptoms = patient.get("symptoms") or []
    chips_html = "".join(
        f'<span class="hm-chip">{html.escape(str(sym).title())}</span>' for sym in symptoms
    ) or '<span style="color:#718477;">Not specified</span>'

    warning_signs = assessment.get("warning_signs") or []
    factors_heading = assessment.get("factors_heading") or "Key factors identified"
    signs_html = ""
    if warning_signs:
        items = "".join(f"<li><strong>{html.escape(str(s))}</strong></li>" for s in warning_signs)
        signs_html = (
            f'<div style="margin-top:0.55rem;font-size:0.9rem;color:{COLOR_TEXT};">'
            f"<strong>{html.escape(str(factors_heading))}:</strong>"
            f'<ul class="hm-rec-list" style="margin-bottom:0.2rem;">{items}</ul>'
            "</div>"
        )

    precautions_heading = guidance.get("precautions_heading") or "General Precautions & Self-Care"
    precautions = guidance.get("precautions_and_self_care") or []
    precautions_html = "".join(f"<li>{html.escape(str(p))}</li>" for p in precautions)

    date_display = format_display_date(report.get("assessment_date"))
    id_badge = (
        f'<span style="font-size:0.84rem;color:{COLOR_SECONDARY};font-weight:600;">Report #{assessment_id}</span>'
        if assessment_id is not None
        else ""
    )

    render_html(
        f"""
        <div class="hm-card">
            <div class="hm-report-header">
                <div>
                    <div style="font-size:1.25rem;font-weight:800;color:{COLOR_FOREST};">
                        Health Assessment Report
                    </div>
                    <div style="font-size:0.85rem;color:{COLOR_SECONDARY};">
                        Prepared on {html.escape(date_display)}
                    </div>
                </div>
                <div style="display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;">
                    {id_badge}
                    {urgency_pill_html(urgency)}
                </div>
            </div>
            <div class="hm-section-head">1. Patient Information</div>
            <div class="hm-info-grid">
                <div class="hm-info-box">
                    <div class="hm-info-label">Patient Name</div>
                    <div class="hm-info-value">{html.escape(str(patient.get("patient_name", "Patient")))}</div>
                </div>
                <div class="hm-info-box">
                    <div class="hm-info-label">Age</div>
                    <div class="hm-info-value">{html.escape(str(patient.get("age", "N/A")))} years</div>
                </div>
                <div class="hm-info-box">
                    <div class="hm-info-label">Duration</div>
                    <div class="hm-info-value">{html.escape(str(patient.get("duration", "N/A")))}</div>
                </div>
            </div>
            <div class="hm-info-box" style="margin-bottom:0.65rem;">
                <div class="hm-info-label">Reported Symptoms</div>
                <div class="hm-chips">{chips_html}</div>
            </div>
            <div class="hm-info-box">
                <div class="hm-info-label">Additional Relevant Information</div>
                <div class="hm-info-value" style="font-weight:400;">
                    {html.escape(str(patient.get("additional_information", "None provided")))}
                </div>
            </div>
            <div class="hm-section-head">2. Health Assessment &amp; Recommended Action</div>
            <div class="{banner_cls}">
                <div style="font-size:1.12rem;font-weight:800;color:{title_color};margin-bottom:0.35rem;">
                    {html.escape(heading)}
                </div>
                <p style="margin:0 0 0.45rem 0;font-weight:600;color:{COLOR_TEXT};line-height:1.55;">
                    {html.escape(str(assessment.get("summary", "")))}
                </p>
                <p style="margin:0;color:{COLOR_TEXT};line-height:1.55;font-size:0.95rem;">
                    {html.escape(str(assessment.get("explanation", "")))}
                </p>
                {signs_html}
                <div class="hm-action-box">
                    <strong>Recommended Action:</strong> {html.escape(str(report.get("recommended_action", "")))}
                </div>
            </div>
            <div class="hm-section-head">3. Healthcare Guidance</div>
            <p style="color:{COLOR_TEXT};line-height:1.62;font-size:0.96rem;margin:0 0 0.65rem 0;">
                {html.escape(str(guidance.get("overview", "")))}
            </p>
            <div style="font-weight:700;color:{COLOR_FOREST};font-size:0.94rem;">
                {html.escape(str(precautions_heading))}
            </div>
            <ul class="hm-rec-list">{precautions_html}</ul>
            <div class="hm-card-soft">
                <div style="font-weight:700;color:{COLOR_FOREST};font-size:0.92rem;margin-bottom:0.25rem;">
                    Warning Signs Requiring Medical Attention
                </div>
                <div style="font-size:0.92rem;color:{COLOR_TEXT};line-height:1.55;">
                    {html.escape(str(guidance.get("warning_signs_to_watch", "")))}
                </div>
            </div>
            <div class="hm-card-soft">
                <div style="font-weight:700;color:{COLOR_FOREST};font-size:0.92rem;margin-bottom:0.25rem;">
                    Clear Next Steps
                </div>
                <div style="font-size:0.92rem;color:{COLOR_TEXT};line-height:1.55;">
                    {html.escape(str(guidance.get("next_steps", "")))}
                </div>
            </div>
            <div class="hm-disclaimer-box">
                <strong>Medical Disclaimer:</strong> {html.escape(str(report.get("medical_disclaimer", "")))}
            </div>
        </div>
        """
    )

    if show_pdf_download:
        pdf_bytes = generate_report_pdf(report, assessment_id=assessment_id)
        file_suffix = f"_{assessment_id}" if assessment_id is not None else ""
        st.download_button(
            label="Download Report as PDF",
            data=pdf_bytes,
            file_name=f"HealthMate_AI_Report{file_suffix}.pdf",
            mime="application/pdf",
            type="primary",
            key=download_key,
        )
