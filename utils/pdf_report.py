"""Professional PDF generator for HealthMate AI unified assessment reports.

Generates PDFs strictly from the sanitized unified patient-facing report dict.
Never includes Gemini metadata, internal agent names, API status, or traces.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fpdf import FPDF

from utils.config import EMERGENCY_CONTACT_EDHI, EMERGENCY_CONTACT_RESCUE, MENTAL_HEALTH_HELPLINE

# Approved colour palette (RGB tuples)
_FOREST = (53, 87, 71)       # #355747
_SAGE = (168, 184, 160)      # #A8B8A0
_IVORY = (245, 244, 236)     # #F5F4EC
_TEXT = (38, 53, 45)         # #26352D
_MUTED = (113, 132, 119)     # #718477
_BORDER = (220, 228, 218)    # #DCE4DA
_EMERGENCY = (184, 50, 50)   # #B83232
_AMBER = (166, 107, 32)      # #A66B20
_WHITE = (255, 255, 255)

_UNICODE_REPLACEMENTS = {
    "\u2013": "-",
    "\u2014": "--",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2022": "-",
    "\u2026": "...",
    "\u00a0": " ",
}


def _safe_text(value: Any) -> str:
    """Convert text safely for core PDF Helvetica encoding."""
    text = str(value if value is not None else "")
    for src, dst in _UNICODE_REPLACEMENTS.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _format_date(iso_value: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_value)
        return dt.strftime("%B %d, %Y at %I:%M %p UTC")
    except Exception:
        return iso_value or "N/A"


def _urgency_color(category: str) -> tuple[int, int, int]:
    if category == "EMERGENCY":
        return _EMERGENCY
    if category == "NEEDS MEDICAL CONSULTATION":
        return _AMBER
    return _FOREST


class _ReportPDF(FPDF):
    def header(self) -> None:
        # Brand top banner
        self.set_fill_color(*_FOREST)
        self.rect(0, 0, 210, 24, style="F")
        self.set_xy(14, 6)
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(*_WHITE)
        self.cell(120, 8, "HealthMate AI", align="L")
        self.set_xy(14, 14)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*_IVORY)
        self.cell(120, 5, "Unified Health Assessment Report", align="L")
        self.set_xy(130, 9)
        self.set_font("Helvetica", "I", 8.5)
        self.set_text_color(*_IVORY)
        self.cell(66, 6, "Educational Healthcare Assistance", align="R")
        self.set_y(30)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_draw_color(*_BORDER)
        self.line(14, self.get_y() - 2, 196, self.get_y() - 2)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*_MUTED)
        self.cell(
            130,
            6,
            "HealthMate AI - Informational & Educational Use Only (Not a Medical Diagnosis)",
            align="L",
        )
        self.cell(52, 6, f"Page {self.page_no()}", align="R")

    def section_heading(self, title: str) -> None:
        self.ln(3)
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*_FOREST)
        self.cell(0, 7, _safe_text(title), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*_SAGE)
        self.set_line_width(0.5)
        self.line(14, self.get_y(), 196, self.get_y())
        self.set_line_width(0.2)
        self.ln(2.5)


def generate_report_pdf(
    report: dict[str, Any],
    assessment_id: int | None = None,
) -> bytes:
    """Generate a professionally formatted PDF byte string from a unified report."""
    pdf = _ReportPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(14, 30, 14)
    pdf.add_page()

    patient = report.get("patient_information", {})
    assessment = report.get("health_assessment", {})
    guidance = report.get("healthcare_guidance", {})
    urgency = str(assessment.get("urgency_category", "GENERAL GUIDANCE"))
    accent = _urgency_color(urgency)

    # Meta row
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(*_MUTED)
    date_label = _format_date(str(report.get("assessment_date", "")))
    meta = f"Assessment Date: {date_label}"
    if assessment_id is not None:
        meta = f"Report ID: #{assessment_id}    |    {meta}"
    pdf.cell(0, 6, _safe_text(meta), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)

    # Urgency Banner
    pdf.set_fill_color(*accent)
    pdf.set_text_color(*_WHITE)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 9, _safe_text(f"  URGENCY CATEGORY: {urgency}"), fill=True, new_x="LMARGIN", new_y="NEXT")
    if urgency == "EMERGENCY":
        contact_line = (
            f"  Emergency Contacts: Rescue {EMERGENCY_CONTACT_RESCUE}  |  Edhi {EMERGENCY_CONTACT_EDHI}"
        )
        if MENTAL_HEALTH_HELPLINE:
            contact_line += f"  |  Support: {MENTAL_HEALTH_HELPLINE}"
        pdf.set_fill_color(*_IVORY)
        pdf.set_text_color(*_EMERGENCY)
        pdf.set_draw_color(*_EMERGENCY)
        pdf.set_font("Helvetica", "B", 9.8)
        pdf.cell(0, 7.5, _safe_text(contact_line), fill=True, border=1, new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*_BORDER)
    pdf.ln(2)

    # A. Patient Information
    pdf.section_heading("1. Patient Information")
    pdf.set_fill_color(*_IVORY)
    pdf.set_draw_color(*_BORDER)
    info_rows = [
        ("Patient Name", patient.get("patient_name", "Patient")),
        ("Age", f"{patient.get('age', 'N/A')} years"),
        ("Reported Symptoms", patient.get("symptoms_summary", "Not specified")),
        ("Duration", patient.get("duration", "Not specified")),
        ("Additional Information", patient.get("additional_information", "None provided")),
    ]
    for label, val in info_rows:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*_FOREST)
        pdf.cell(48, 6.5, _safe_text(f"{label}:"), fill=True, border="B")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*_TEXT)
        pdf.multi_cell(134, 6.5, _safe_text(val), fill=True, border="B", new_x="LMARGIN", new_y="NEXT")

    # B. Health Assessment
    pdf.section_heading("2. Health Assessment")
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(*accent)
    pdf.multi_cell(0, 6, _safe_text(assessment.get("summary", "")), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*_TEXT)
    pdf.multi_cell(0, 5.8, _safe_text(assessment.get("explanation", "")), new_x="LMARGIN", new_y="NEXT")

    warning_signs = assessment.get("warning_signs") or []
    if warning_signs:
        factors_heading = assessment.get("factors_heading") or "Key Factors Noted"
        pdf.ln(1.5)
        pdf.set_font("Helvetica", "B", 9.8)
        pdf.set_text_color(*_FOREST)
        pdf.cell(0, 6, _safe_text(f"{factors_heading}:"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.8)
        pdf.set_text_color(*_TEXT)
        for sign in warning_signs:
            pdf.multi_cell(0, 5.5, _safe_text(f"  - {sign}"), new_x="LMARGIN", new_y="NEXT")

    # C. Recommended Action
    pdf.section_heading("3. Recommended Action")
    pdf.set_fill_color(*_IVORY)
    pdf.set_draw_color(*accent)
    pdf.set_line_width(0.4)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(*_TEXT)
    pdf.multi_cell(
        0,
        6.2,
        _safe_text(report.get("recommended_action", "")),
        fill=True,
        border=1,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_line_width(0.2)

    # D. Healthcare Guidance
    pdf.section_heading("4. Healthcare Guidance")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*_TEXT)
    pdf.multi_cell(0, 5.8, _safe_text(guidance.get("overview", "")), new_x="LMARGIN", new_y="NEXT")

    precautions = guidance.get("precautions_and_self_care") or []
    if precautions:
        precautions_heading = guidance.get("precautions_heading") or "General Precautions & Self-Care"
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*_FOREST)
        pdf.cell(0, 6, _safe_text(f"{precautions_heading}:"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.8)
        pdf.set_text_color(*_TEXT)
        for item in precautions:
            pdf.multi_cell(0, 5.6, _safe_text(f"  - {item}"), new_x="LMARGIN", new_y="NEXT")

    watch_text = guidance.get("warning_signs_to_watch", "")
    if watch_text:
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*_FOREST)
        pdf.cell(0, 6, "Warning Signs Requiring Medical Attention:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.8)
        pdf.set_text_color(*_TEXT)
        pdf.multi_cell(0, 5.6, _safe_text(watch_text), new_x="LMARGIN", new_y="NEXT")

    next_steps = guidance.get("next_steps", "")
    if next_steps:
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*_FOREST)
        pdf.cell(0, 6, "Clear Next Steps:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.8)
        pdf.set_text_color(*_TEXT)
        pdf.multi_cell(0, 5.6, _safe_text(next_steps), new_x="LMARGIN", new_y="NEXT")

    # E. Medical Disclaimer
    pdf.ln(4)
    pdf.set_fill_color(*_IVORY)
    pdf.set_draw_color(*_BORDER)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(*_FOREST)
    pdf.cell(0, 6, "Medical Disclaimer", fill=True, border="TLR", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(*_MUTED)
    pdf.multi_cell(
        0,
        5.2,
        _safe_text(report.get("medical_disclaimer", "")),
        fill=True,
        border="BLR",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    return bytes(pdf.output())
