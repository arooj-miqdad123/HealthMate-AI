"""Patient Dashboard, New Health Assessment, History, and Profile pages.

Strictly hides all internal technical details (no Gemini, model, API status,
fallback labels, agent names, or execution traces).
"""

from __future__ import annotations

import html
from typing import Any, Callable

import streamlit as st

from orchestrator import HealthMateOrchestrator
from utils.auth import require_role, update_profile
from utils.config import APP_NAME, DISCLAIMER_TEXT, ROLE_PATIENT
from utils.database import HealthMateDB
from utils.pdf_report import generate_report_pdf
from utils.report import build_unified_report
from utils.ui import (
    COLOR_BORDER,
    COLOR_FOREST,
    COLOR_SECONDARY,
    COLOR_TEXT,
    brand_logo_svg,
    format_display_date,
    render_footer,
    render_html,
    render_unified_report,
    urgency_pill_html,
)

EMPTY_HISTORY_MESSAGE = (
    "You haven't completed any health assessments yet. "
    "Start your first assessment to see your results here."
)


def _guard_patient(db: HealthMateDB) -> dict[str, Any]:
    return require_role(db, st.session_state.get("session_token"), ROLE_PATIENT)


def _render_patient_sidebar(
    user: dict[str, Any],
    current_page: str,
    navigate: Callable[[str], None],
    logout: Callable[[], None],
) -> None:
    with st.sidebar:
        render_html(
            f"""
            <div class="hm-brand-row" style="margin-bottom:0.85rem;">
                {brand_logo_svg(32)}
                <span class="hm-brand-name">{APP_NAME}</span>
            </div>
            <div class="hm-card-soft" style="padding:0.75rem 0.9rem;margin-bottom:0.9rem;">
                <div style="font-size:0.74rem;text-transform:uppercase;letter-spacing:0.05em;
                     color:{COLOR_SECONDARY};font-weight:700;">Signed in as</div>
                <div style="font-size:0.96rem;font-weight:700;color:{COLOR_FOREST};">
                    {html.escape(user["full_name"])}
                </div>
                <div style="font-size:0.8rem;color:{COLOR_SECONDARY};">
                    {html.escape(user["email"])}
                </div>
            </div>
            """
        )

        items = [
            ("patient_dashboard", "Dashboard"),
            ("patient_assessment", "New Health Assessment"),
            ("patient_history", "Assessment History"),
            ("patient_profile", "My Profile"),
        ]
        for page_key, label in items:
            btn_type = "primary" if current_page == page_key else "secondary"
            if st.button(label, key=f"psb_{page_key}", type=btn_type, use_container_width=True):
                navigate(page_key)

        st.divider()
        if st.button("Logout", key="psb_logout", use_container_width=True):
            logout()


def render_patient_area(
    db: HealthMateDB,
    current_page: str,
    navigate: Callable[[str], None],
    logout: Callable[[], None],
) -> None:
    """Route authenticated PATIENT views with live role enforcement."""
    user = _guard_patient(db)
    _render_patient_sidebar(user, current_page, navigate, logout)

    if current_page == "patient_assessment":
        _render_new_assessment(db, user, navigate)
    elif current_page == "patient_history":
        _render_assessment_history(db, user, navigate)
    elif current_page == "patient_profile":
        _render_patient_profile(db, user, logout)
    else:
        _render_patient_dashboard(db, user, navigate)

    render_footer(DISCLAIMER_TEXT)


def _render_patient_dashboard(
    db: HealthMateDB,
    user: dict[str, Any],
    navigate: Callable[[str], None],
) -> None:
    assessments = db.list_patient_assessments(int(user["id"]))
    total_saved = len(assessments)
    latest_category = assessments[0]["urgency_category"] if assessments else "None yet"
    latest_date = (
        format_display_date(assessments[0]["created_at"]) if assessments else "No assessments yet"
    )

    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <div style="font-size:0.8rem;font-weight:700;text-transform:uppercase;
                 letter-spacing:0.05em;color:{COLOR_SECONDARY};">Patient Dashboard</div>
            <h1 style="margin:0.25rem 0 0.3rem 0;font-size:1.8rem;">
                Welcome back, {html.escape(user["full_name"])}
            </h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.96rem;">
                Start a new health assessment or review your saved assessment reports below.
            </p>
        </div>
        """
    )

    action_col1, action_col2, action_col3 = st.columns([1.4, 1.2, 1.2])
    with action_col1:
        if st.button("New Health Assessment", key="dash_new_assess", type="primary", use_container_width=True):
            st.session_state.pop("pending_assessment_report", None)
            st.session_state.pop("pending_assessment_saved_id", None)
            navigate("patient_assessment")
    with action_col2:
        if st.button("View Assessment History", key="dash_history", use_container_width=True):
            navigate("patient_history")
    with action_col3:
        if st.button("Manage Profile", key="dash_profile", use_container_width=True):
            navigate("patient_profile")

    render_html(
        f"""
        <div class="hm-kpi-grid" style="margin-top:1rem;">
            <div class="hm-kpi">
                <div class="hm-kpi-label">Total Saved Assessments</div>
                <div class="hm-kpi-value">{total_saved}</div>
                <div class="hm-kpi-sub">Private to your account</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">Latest Assessment Category</div>
                <div style="margin-top:0.45rem;">
                    {urgency_pill_html(latest_category) if assessments else f'<span style="color:{COLOR_SECONDARY};font-weight:600;">No assessments yet</span>'}
                </div>
                <div class="hm-kpi-sub">{html.escape(latest_date)}</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">Account Member Since</div>
                <div class="hm-kpi-value" style="font-size:1.25rem;margin-top:0.35rem;">
                    {html.escape(format_display_date(user["created_at"]).split(" · ")[0])}
                </div>
                <div class="hm-kpi-sub">{html.escape(user["email"])}</div>
            </div>
        </div>
        """
    )

    st.markdown("### Recent Assessments")
    if not assessments:
        render_html(
            f"""
            <div class="hm-empty-state">
                <div style="font-size:1.08rem;font-weight:700;color:{COLOR_FOREST};margin-bottom:0.35rem;">
                    No Saved Assessments Yet
                </div>
                <p style="color:{COLOR_SECONDARY};margin:0;">
                    {html.escape(EMPTY_HISTORY_MESSAGE)}
                </p>
            </div>
            """
        )
        return

    for item in assessments[:5]:
        symptoms_text = ", ".join(s.title() for s in item["symptoms"])
        col_info, col_btn = st.columns([4.2, 1.3], vertical_alignment="center")
        with col_info:
            render_html(
                f"""
                <div class="hm-card-soft" style="margin-bottom:0.4rem;">
                    <div style="display:flex;justify-content:space-between;align-items:center;
                         flex-wrap:wrap;gap:0.5rem;margin-bottom:0.3rem;">
                        <span style="font-weight:700;color:{COLOR_FOREST};">
                            {html.escape(symptoms_text)}
                        </span>
                        {urgency_pill_html(item["urgency_category"])}
                    </div>
                    <div style="font-size:0.84rem;color:{COLOR_SECONDARY};">
                        {html.escape(format_display_date(item["created_at"]))}
                        &nbsp;•&nbsp; Duration: {html.escape(item["duration"])}
                    </div>
                </div>
                """
            )
        with col_btn:
            if st.button("View Report", key=f"dash_view_{item['id']}", use_container_width=True):
                st.session_state["selected_report_id"] = int(item["id"])
                navigate("patient_history")


def _finalize_assessment(
    db: HealthMateDB,
    user: dict[str, Any],
    assessment_result: Any,
    consent_save: bool,
) -> None:
    """Build and optionally persist the unified report in session state."""
    unified = build_unified_report(
        assessment=assessment_result,
        patient_name=user["full_name"],
    )
    saved_id: int | None = None
    if consent_save:
        saved_id = db.save_assessment(
            user_id=int(user["id"]),
            patient_name=user["full_name"],
            age=int(assessment_result.patient.age or 0),
            symptoms=assessment_result.patient.symptoms,
            duration=assessment_result.patient.duration,
            additional_information=assessment_result.patient.additional_information,
            urgency_category=unified["health_assessment"]["urgency_category"],
            unified_report=unified,
            created_at=unified["assessment_date"],
        )
    st.session_state["pending_assessment_report"] = unified
    st.session_state["pending_assessment_saved_id"] = saved_id
    st.session_state["pending_assessment_consented"] = consent_save


def _render_new_assessment(
    db: HealthMateDB,
    user: dict[str, Any],
    navigate: Callable[[str], None],
) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">New Health Assessment</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Complete the fields below to receive one unified educational health assessment report.
            </p>
        </div>
        """
    )

    with st.container(border=True):
        render_html(
            f'<h2 style="color:{COLOR_FOREST};font-size:1.22rem;font-weight:800;'
            f'margin:0.2rem 0 0.65rem 0;padding-bottom:0.45rem;'
            f'border-bottom:1px solid {COLOR_BORDER};">Patient Information</h2>'
        )
        st.caption(
            "Share only the details relevant to your current symptoms. "
            "Avoid adding unnecessary personal identifiers."
        )

        with st.form("patient_assessment_form", clear_on_submit=False):
            col_age, col_duration = st.columns([1, 2])
            with col_age:
                age = st.number_input(
                    "Patient Age (years) *",
                    min_value=0,
                    max_value=120,
                    value=None,
                    step=1,
                    placeholder="e.g., 28",
                    help="Enter a whole number between 0 and 120.",
                )
            with col_duration:
                duration = st.text_input(
                    "Duration of Symptoms *",
                    placeholder="e.g., 1 day, 4 days, 2 weeks",
                    help="Describe how long these symptoms have been present.",
                )

            symptoms = st.text_area(
                "Symptoms *",
                height=105,
                placeholder="e.g., Mild headache and tiredness (separate multiple symptoms with commas or 'and')",
            )

            additional_info = st.text_area(
                "Additional Relevant Information (Optional)",
                height=85,
                placeholder="e.g., Started after a busy day or poor sleep",
            )

            consent_save = st.checkbox(
                "Save this assessment to my private Assessment History",
                value=True,
                help=(
                    "With your consent, HealthMate AI stores this report securely in your "
                    "account so you can view or download it later. You can delete it anytime."
                ),
            )

            submitted = st.form_submit_button(
                "Assess My Health",
                type="primary",
                use_container_width=True,
            )

    if submitted:
        orchestrator = HealthMateOrchestrator()
        status, record, _urgency, clarification = orchestrator.get_clarification_questions(
            age=age,
            symptoms=symptoms,
            duration=duration,
            additional_information=additional_info,
        )

        if status == "invalid_input":
            st.session_state.pop("pending_assessment_report", None)
            st.session_state.pop("pending_assessment_saved_id", None)
            st.session_state.pop("clarification_state", None)
            st.error("Please review the following details before submitting:")
            for err in record.errors:
                st.warning(err)
        elif status == "needs_clarification":
            st.session_state.pop("pending_assessment_report", None)
            st.session_state.pop("pending_assessment_saved_id", None)
            st.session_state.pop("clarification_state", None)
            st.info(
                "We couldn't recognize clear symptoms from your description. "
                "Please describe what you are feeling in a few simple words "
                "(for example, 'mild headache', 'fever', 'cough', or 'stomach pain')."
            )
        elif status == "emergency":
            # Never ask follow-up questions for EMERGENCY cases.
            st.session_state.pop("clarification_state", None)
            with st.spinner("Preparing urgent guidance..."):
                assessment_result = orchestrator.run_assessment(
                    age=age,
                    symptoms=symptoms,
                    duration=duration,
                    additional_information=additional_info,
                )
            _finalize_assessment(db, user, assessment_result, consent_save)
        elif clarification.has_questions:
            st.session_state.pop("pending_assessment_report", None)
            st.session_state.pop("pending_assessment_saved_id", None)
            st.session_state["clarification_state"] = {
                "age": age,
                "symptoms": symptoms,
                "duration": duration,
                "additional_information": additional_info,
                "consent_save": consent_save,
                "questions": clarification.questions,
            }
        else:
            st.session_state.pop("clarification_state", None)
            with st.spinner("Preparing your health assessment report..."):
                assessment_result = orchestrator.run_assessment(
                    age=age,
                    symptoms=symptoms,
                    duration=duration,
                    additional_information=additional_info,
                    include_clarification_trace=True,
                )
            _finalize_assessment(db, user, assessment_result, consent_save)

    clar_state = st.session_state.get("clarification_state")
    if clar_state is not None:
        st.markdown("---")
        with st.container(border=True):
            st.markdown("#### A Few Quick Optional Questions")
            st.caption(
                "Sharing these extra details helps make your assessment report more relevant. "
                "You can answer below and click Continue, or skip straight to your report."
            )
            with st.form("clarification_followup_form"):
                answers: list[str] = []
                for idx, question in enumerate(clar_state["questions"]):
                    ans = st.text_input(
                        question,
                        key=f"clar_ans_{idx}",
                        placeholder="Optional short answer",
                    )
                    answers.append(ans.strip())
                btn_c, btn_s, _ = st.columns([1.2, 1.5, 2.0])
                with btn_c:
                    cont_clicked = st.form_submit_button(
                        "Continue", type="primary", use_container_width=True
                    )
                with btn_s:
                    skip_clicked = st.form_submit_button(
                        "Skip and get my report", type="secondary", use_container_width=True
                    )

            if cont_clicked or skip_clicked:
                combined_note = (clar_state.get("additional_information") or "").strip()
                if cont_clicked:
                    extra_parts = [
                        f"{q} {a}"
                        for q, a in zip(clar_state["questions"], answers)
                        if a
                    ]
                    if extra_parts:
                        addition = " ; ".join(extra_parts)
                        combined_note = f"{combined_note} ; {addition}".strip(" ;")
                orchestrator = HealthMateOrchestrator()
                with st.spinner("Preparing your health assessment report..."):
                    assessment_result = orchestrator.run_assessment(
                        age=clar_state["age"],
                        symptoms=clar_state["symptoms"],
                        duration=clar_state["duration"],
                        additional_information=combined_note,
                        include_clarification_trace=True,
                    )
                saved_consent = bool(clar_state.get("consent_save", True))
                st.session_state.pop("clarification_state", None)
                if assessment_result.status == "needs_clarification":
                    st.info(assessment_result.clarification_message)
                else:
                    _finalize_assessment(db, user, assessment_result, saved_consent)

    pending_report = st.session_state.get("pending_assessment_report")
    if pending_report is not None:
        saved_id = st.session_state.get("pending_assessment_saved_id")
        st.markdown("---")
        if saved_id is not None:
            st.success(f"This report has been saved to your Assessment History (Report #{saved_id}).")
        else:
            st.info(
                "This report was not saved because storage consent was unchecked. "
                "You can still download a PDF copy below or consent to save it now."
            )
            if st.button("Consent & Save to My History", key="save_unconsented_report"):
                patient_info = pending_report["patient_information"]
                new_id = db.save_assessment(
                    user_id=int(user["id"]),
                    patient_name=patient_info["patient_name"],
                    age=int(patient_info["age"]),
                    symptoms=patient_info["symptoms"],
                    duration=patient_info["duration"],
                    additional_information=(
                        ""
                        if patient_info["additional_information"] == "None provided"
                        else patient_info["additional_information"]
                    ),
                    urgency_category=pending_report["health_assessment"]["urgency_category"],
                    unified_report=pending_report,
                    created_at=pending_report["assessment_date"],
                )
                st.session_state["pending_assessment_saved_id"] = new_id
                st.session_state["pending_assessment_consented"] = True
                st.rerun()

        render_unified_report(
            pending_report,
            assessment_id=saved_id,
            show_pdf_download=True,
            download_key=f"new_report_pdf_{saved_id or 'temp'}",
        )


def _render_assessment_history(
    db: HealthMateDB,
    user: dict[str, Any],
    navigate: Callable[[str], None],
) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">Assessment History</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                View, download as PDF, or delete your saved health assessment reports.
            </p>
        </div>
        """
    )

    # Check if user opened a specific report
    selected_id = st.session_state.get("selected_report_id")
    if selected_id is not None:
        record = db.get_assessment_for_user(
            int(selected_id),
            requesting_user_id=int(user["id"]),
            requesting_role=user["role"],
        )
        if record is None:
            st.session_state.pop("selected_report_id", None)
        else:
            if st.button("← Back to Assessment History", key="back_to_history"):
                st.session_state.pop("selected_report_id", None)
                st.rerun()
            render_unified_report(
                record["unified_report"],
                assessment_id=record["id"],
                show_pdf_download=True,
                download_key=f"hist_detail_pdf_{record['id']}",
            )
            return

    assessments = db.list_patient_assessments(int(user["id"]))
    if not assessments:
        render_html(
            f"""
            <div class="hm-empty-state">
                <div style="font-size:1.12rem;font-weight:700;color:{COLOR_FOREST};margin-bottom:0.4rem;">
                    No Assessments Found
                </div>
                <p style="color:{COLOR_SECONDARY};margin:0;">
                    {html.escape(EMPTY_HISTORY_MESSAGE)}
                </p>
            </div>
            """
        )
        _, mid, _ = st.columns([1.4, 1.4, 1.4])
        with mid:
            if st.button("Start Your First Assessment", type="primary", use_container_width=True):
                navigate("patient_assessment")
        return

    confirm_delete_id = st.session_state.get("confirm_delete_assessment_id")

    for item in assessments:
        aid = int(item["id"])
        symptoms_summary = ", ".join(s.title() for s in item["symptoms"])
        pdf_bytes = generate_report_pdf(item["unified_report"], assessment_id=aid)

        with st.container(border=True):
            c_info, c_view, c_pdf, c_del = st.columns(
                [3.4, 1.0, 1.2, 0.9], vertical_alignment="center"
            )
            with c_info:
                render_html(
                    f"""
                    <div style="padding:0.25rem 0.2rem;">
                        <div style="display:flex;align-items:center;gap:0.6rem;flex-wrap:wrap;margin-bottom:0.25rem;">
                            <strong style="color:{COLOR_FOREST};font-size:0.98rem;">
                                {html.escape(symptoms_summary)}
                            </strong>
                            {urgency_pill_html(item["urgency_category"])}
                        </div>
                        <div style="font-size:0.84rem;color:{COLOR_SECONDARY};">
                            Report #{aid} &nbsp;•&nbsp;
                            {html.escape(format_display_date(item["created_at"]))}
                            &nbsp;•&nbsp; Duration: {html.escape(item["duration"])}
                        </div>
                    </div>
                    """
                )
            with c_view:
                if st.button("View Report", key=f"h_view_{aid}", use_container_width=True):
                    st.session_state["selected_report_id"] = aid
                    st.rerun()
            with c_pdf:
                st.download_button(
                    "Download PDF",
                    data=pdf_bytes,
                    file_name=f"HealthMate_AI_Report_{aid}.pdf",
                    mime="application/pdf",
                    key=f"h_pdf_{aid}",
                    use_container_width=True,
                )
            with c_del:
                if st.button("Delete", key=f"h_del_{aid}", use_container_width=True):
                    st.session_state["confirm_delete_assessment_id"] = aid
                    st.rerun()

            if confirm_delete_id == aid:
                st.warning(
                    f"Are you sure you want to permanently delete Report #{aid}? "
                    "This action cannot be undone."
                )
                dc1, dc2, _ = st.columns([1.0, 1.0, 2.5])
                with dc1:
                    if st.button("Confirm Delete", key=f"h_cdel_{aid}", type="primary"):
                        db.delete_assessment_for_user(
                            aid,
                            requesting_user_id=int(user["id"]),
                            requesting_role=user["role"],
                        )
                        st.session_state.pop("confirm_delete_assessment_id", None)
                        st.success(f"Report #{aid} has been deleted.")
                        st.rerun()
                with dc2:
                    if st.button("Cancel", key=f"h_cancel_{aid}"):
                        st.session_state.pop("confirm_delete_assessment_id", None)
                        st.rerun()


def _render_patient_profile(
    db: HealthMateDB,
    user: dict[str, Any],
    logout: Callable[[], None],
) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">My Profile</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Review and update your personal account information.
            </p>
        </div>
        """
    )

    with st.container(border=True):
        st.markdown("#### Account Details")
        with st.form("patient_profile_form"):
            new_name = st.text_input("Full Name", value=user["full_name"])
            new_email = st.text_input("Email Address", value=user["email"])
            st.caption(
                f"Account created on {format_display_date(user['created_at'])}"
            )
            save_clicked = st.form_submit_button("Update Profile", type="primary")

        if save_clicked:
            ok, errors, _updated = update_profile(
                db,
                st.session_state.get("session_token"),
                new_name,
                new_email,
            )
            if ok:
                st.success("Your profile has been updated.")
                st.rerun()
            else:
                for err in errors:
                    st.error(err)

    st.markdown("")
    with st.container(border=True):
        st.markdown("#### Session & Account Control")
        c1, c2 = st.columns([1.2, 2.2])
        with c1:
            if st.button("Logout", key="prof_logout", use_container_width=True):
                logout()

        st.divider()
        st.markdown("**Delete Account**")
        st.caption(
            "Deleting your account permanently removes your profile and all saved "
            "health assessment records associated with your account."
        )
        confirm_acct = st.checkbox(
            "I understand that deleting my account and saved reports is permanent.",
            key="confirm_delete_account_chk",
        )
        if st.button(
            "Delete My Account",
            key="prof_delete_account",
            disabled=not confirm_acct,
        ):
            token = st.session_state.get("session_token")
            db.revoke_session(token)
            db.delete_patient_account(int(user["id"]))
            st.session_state.clear()
            st.success("Your account and saved assessments have been deleted.")
            st.query_params["page"] = "landing"
            st.rerun()
