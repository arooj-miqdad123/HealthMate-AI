"""Protected Admin Dashboard, Patients, Assessment Records, Analytics, and Profile."""

from __future__ import annotations

import html
from typing import Any, Callable

import altair as alt
import pandas as pd
import streamlit as st

from utils.auth import require_role, update_profile
from utils.config import APP_NAME, DISCLAIMER_TEXT, ROLE_ADMIN
from utils.database import HealthMateDB
from utils.ui import (
    COLOR_AMBER,
    COLOR_BORDER,
    COLOR_EMERGENCY,
    COLOR_FOREST,
    COLOR_SAGE,
    COLOR_SECONDARY,
    COLOR_TEXT,
    brand_logo_svg,
    format_display_date,
    render_footer,
    render_html,
    render_unified_report,
    urgency_pill_html,
)


def _guard_admin(db: HealthMateDB) -> dict[str, Any]:
    return require_role(db, st.session_state.get("session_token"), ROLE_ADMIN)


def _render_admin_sidebar(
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
                     color:{COLOR_SECONDARY};font-weight:700;">Administrator</div>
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
            ("admin_overview", "Overview"),
            ("admin_patients", "Patients"),
            ("admin_records", "Assessment Records"),
            ("admin_analytics", "Analytics"),
            ("admin_profile", "Admin Profile"),
        ]
        for page_key, label in items:
            btn_type = "primary" if current_page == page_key else "secondary"
            if st.button(label, key=f"asb_{page_key}", type=btn_type, use_container_width=True):
                st.session_state.pop("admin_selected_patient_id", None)
                st.session_state.pop("admin_selected_record_id", None)
                navigate(page_key)

        st.divider()
        if st.button("Logout", key="asb_logout", use_container_width=True):
            logout()


def render_admin_area(
    db: HealthMateDB,
    current_page: str,
    navigate: Callable[[str], None],
    logout: Callable[[], None],
) -> None:
    """Route authenticated ADMIN views with strict DB-verified role enforcement."""
    user = _guard_admin(db)
    _render_admin_sidebar(user, current_page, navigate, logout)

    if current_page == "admin_patients":
        _render_admin_patients(db, user)
    elif current_page == "admin_records":
        _render_admin_records(db, user)
    elif current_page == "admin_analytics":
        _render_admin_analytics(db, user)
    elif current_page == "admin_profile":
        _render_admin_profile(db, user, logout)
    else:
        _render_admin_overview(db, user, navigate)

    render_footer(DISCLAIMER_TEXT)


def _render_admin_overview(
    db: HealthMateDB,
    user: dict[str, Any],
    navigate: Callable[[str], None],
) -> None:
    stats = db.get_admin_overview_stats(user["role"])

    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;
                 letter-spacing:0.05em;color:{COLOR_SECONDARY};">Admin Dashboard</div>
            <h1 style="margin:0.2rem 0 0.3rem 0;font-size:1.8rem;">System Overview</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Live database-driven statistics for registered patients, assessments, and visits.
            </p>
        </div>
        """
    )

    render_html(
        f"""
        <div class="hm-kpi-grid">
            <div class="hm-kpi">
                <div class="hm-kpi-label">Total Registered Patients</div>
                <div class="hm-kpi-value">{stats["total_patients"]}</div>
                <div class="hm-kpi-sub">+{stats["new_registrations_month"]} in last 30 days</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">Total Health Assessments</div>
                <div class="hm-kpi-value">{stats["total_assessments"]}</div>
                <div class="hm-kpi-sub">All saved assessments</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">Today's Assessments</div>
                <div class="hm-kpi-value">{stats["today_assessments"]}</div>
                <div class="hm-kpi-sub">Current UTC day</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">This Week's Assessments</div>
                <div class="hm-kpi-value">{stats["week_assessments"]}</div>
                <div class="hm-kpi-sub">Last 7 days</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">This Month's Assessments</div>
                <div class="hm-kpi-value">{stats["month_assessments"]}</div>
                <div class="hm-kpi-sub">Month to date</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">New Patient Registrations</div>
                <div class="hm-kpi-value">{stats["new_registrations_week"]}</div>
                <div class="hm-kpi-sub">{stats["new_registrations_today"]} today · Last 7 days</div>
            </div>
            <div class="hm-kpi hm-kpi-emergency">
                <div class="hm-kpi-label">Emergency Assessments</div>
                <div class="hm-kpi-value">{stats["emergency_assessments"]}</div>
                <div class="hm-kpi-sub">Highest priority category</div>
            </div>
            <div class="hm-kpi hm-kpi-amber">
                <div class="hm-kpi-label">Needs Medical Consultation</div>
                <div class="hm-kpi-value">{stats["consultation_assessments"]}</div>
                <div class="hm-kpi-sub">Professional evaluation advised</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">General Guidance</div>
                <div class="hm-kpi-value">{stats["general_assessments"]}</div>
                <div class="hm-kpi-sub">Routine educational guidance</div>
            </div>
        </div>
        """
    )

    # Separate Website Visitor Statistics
    st.markdown("### Website Visitor Statistics")
    st.caption(
        "Tracked separately from registered patients using anonymous, non-identifying session tokens "
        "(no IP addresses or personal identifiers stored)."
    )
    render_html(
        f"""
        <div class="hm-kpi-grid">
            <div class="hm-kpi">
                <div class="hm-kpi-label">Total Website Visits</div>
                <div class="hm-kpi-value">{stats["total_visits"]}</div>
                <div class="hm-kpi-sub">Total anonymous session visits</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">Unique Website Visitors</div>
                <div class="hm-kpi-value">{stats["unique_visitors"]}</div>
                <div class="hm-kpi-sub">Distinct browser session hashes</div>
            </div>
            <div class="hm-kpi">
                <div class="hm-kpi-label">Registered Patients</div>
                <div class="hm-kpi-value">{stats["total_patients"]}</div>
                <div class="hm-kpi-sub">Accounts stored in database</div>
            </div>
        </div>
        """
    )

    q1, q2, q3 = st.columns(3)
    with q1:
        if st.button("Manage Patients", key="ov_patients", type="primary", use_container_width=True):
            navigate("admin_patients")
    with q2:
        if st.button("Review Assessment Records", key="ov_records", use_container_width=True):
            navigate("admin_records")
    with q3:
        if st.button("Open Analytics", key="ov_analytics", use_container_width=True):
            navigate("admin_analytics")


def _render_admin_patients(db: HealthMateDB, user: dict[str, Any]) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">Registered Patients</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Search registered patients and review their authorized assessment history.
            </p>
        </div>
        """
    )

    selected_patient_id = st.session_state.get("admin_selected_patient_id")
    if selected_patient_id is not None:
        detail = db.get_patient_detail(user["role"], int(selected_patient_id))
        if detail is None:
            st.session_state.pop("admin_selected_patient_id", None)
        else:
            if st.button("← Back to Patients List", key="adm_back_patients"):
                st.session_state.pop("admin_selected_patient_id", None)
                st.session_state.pop("admin_selected_patient_record_id", None)
                st.rerun()

            render_html(
                f"""
                <div class="hm-card">
                    <div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;
                         letter-spacing:0.05em;color:{COLOR_SECONDARY};">Patient Profile</div>
                    <h2 style="margin:0.2rem 0 0.7rem 0;">{html.escape(detail["full_name"])}</h2>
                    <div class="hm-info-grid">
                        <div class="hm-info-box">
                            <div class="hm-info-label">Patient ID</div>
                            <div class="hm-info-value">#{detail["id"]}</div>
                        </div>
                        <div class="hm-info-box">
                            <div class="hm-info-label">Email Address</div>
                            <div class="hm-info-value">{html.escape(detail["email"])}</div>
                        </div>
                        <div class="hm-info-box">
                            <div class="hm-info-label">Registration Date</div>
                            <div class="hm-info-value">{html.escape(format_display_date(detail["created_at"]))}</div>
                        </div>
                        <div class="hm-info-box">
                            <div class="hm-info-label">Total Assessments</div>
                            <div class="hm-info-value">{detail["total_assessments"]}</div>
                        </div>
                    </div>
                </div>
                """
            )

            sub_record_id = st.session_state.get("admin_selected_patient_record_id")
            if sub_record_id is not None:
                rec = db.get_assessment_for_user(
                    int(sub_record_id),
                    requesting_user_id=int(user["id"]),
                    requesting_role=user["role"],
                )
                if rec is not None:
                    if st.button("← Close Report", key="adm_close_pat_rec"):
                        st.session_state.pop("admin_selected_patient_record_id", None)
                        st.rerun()
                    render_unified_report(
                        rec["unified_report"],
                        assessment_id=rec["id"],
                        show_pdf_download=True,
                        download_key=f"adm_pat_pdf_{rec['id']}",
                    )
                    return

            st.markdown("### Patient Assessment History")
            if not detail["assessments"]:
                st.info("This patient has no saved assessments yet.")
            else:
                for item in detail["assessments"]:
                    syms = ", ".join(s.title() for s in item["symptoms"])
                    c1, c2 = st.columns([4.2, 1.2], vertical_alignment="center")
                    with c1:
                        render_html(
                            f"""
                            <div class="hm-card-soft" style="margin-bottom:0.35rem;">
                                <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;">
                                    <strong style="color:{COLOR_FOREST};">#{item["id"]} — {html.escape(syms)}</strong>
                                    {urgency_pill_html(item["urgency_category"])}
                                </div>
                                <div style="font-size:0.84rem;color:{COLOR_SECONDARY};margin-top:0.2rem;">
                                    {html.escape(format_display_date(item["created_at"]))}
                                    &nbsp;•&nbsp; Duration: {html.escape(item["duration"])}
                                </div>
                            </div>
                            """
                        )
                    with c2:
                        if st.button("View Report", key=f"adm_p_rec_{item['id']}", use_container_width=True):
                            st.session_state["admin_selected_patient_record_id"] = int(item["id"])
                            st.rerun()
            return

    search = st.text_input(
        "Search patients by name or email",
        placeholder="e.g., Sarah or sarah@example.com",
        key="adm_patient_search",
    )
    patients = db.list_patients(user["role"], search=search)

    if not patients:
        render_html(
            """
            <div class="hm-empty-state">
                <div style="font-weight:700;color:#355747;">No matching patients found.</div>
            </div>
            """
        )
        return

    df = pd.DataFrame(
        [
            {
                "Patient ID": p["id"],
                "Full Name": p["full_name"],
                "Email Address": p["email"],
                "Registration Date": format_display_date(p["created_at"]),
                "Total Assessments": p["total_assessments"],
                "Latest Assessment": format_display_date(p["latest_assessment_at"]),
            }
            for p in patients
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("#### View Patient Details")
    for p in patients:
        c1, c2 = st.columns([4.2, 1.3], vertical_alignment="center")
        with c1:
            render_html(
                f"""
                <div class="hm-card-soft" style="padding:0.65rem 0.9rem;margin-bottom:0.35rem;">
                    <strong style="color:{COLOR_FOREST};">#{p["id"]} {html.escape(p["full_name"])}</strong>
                    <span style="color:{COLOR_SECONDARY};font-size:0.86rem;">
                        &nbsp;({html.escape(p["email"])}) — {p["total_assessments"]} assessment(s)
                    </span>
                </div>
                """
            )
        with c2:
            if st.button("View Details", key=f"adm_view_pat_{p['id']}", use_container_width=True):
                st.session_state["admin_selected_patient_id"] = int(p["id"])
                st.rerun()


def _render_admin_records(db: HealthMateDB, user: dict[str, Any]) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">Assessment Records</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Authorized administrative review of saved health assessments.
                Access is restricted strictly to administrator accounts.
            </p>
        </div>
        """
    )

    selected_id = st.session_state.get("admin_selected_record_id")
    if selected_id is not None:
        rec = db.get_assessment_for_user(
            int(selected_id),
            requesting_user_id=int(user["id"]),
            requesting_role=user["role"],
        )
        if rec is None:
            st.session_state.pop("admin_selected_record_id", None)
        else:
            if st.button("← Back to Assessment Records", key="adm_back_records"):
                st.session_state.pop("admin_selected_record_id", None)
                st.rerun()
            render_unified_report(
                rec["unified_report"],
                assessment_id=rec["id"],
                show_pdf_download=True,
                download_key=f"adm_rec_pdf_{rec['id']}",
            )
            return

    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([1.6, 1.4, 1.1, 1.1])
        with f1:
            search = st.text_input(
                "Search name, email, or symptom",
                placeholder="e.g., fever or john@example.com",
                key="adm_rec_search",
            )
        with f2:
            urgency_choice = st.selectbox(
                "Urgency Category",
                options=[
                    "All Categories",
                    "EMERGENCY",
                    "NEEDS MEDICAL CONSULTATION",
                    "GENERAL GUIDANCE",
                ],
                key="adm_rec_urgency",
            )
        with f3:
            start_dt = st.date_input("Start Date", value=None, key="adm_rec_start")
        with f4:
            end_dt = st.date_input("End Date", value=None, key="adm_rec_end")

    records = db.list_all_assessments(
        user["role"],
        urgency_filter=None if urgency_choice == "All Categories" else urgency_choice,
        search=search,
        start_date=start_dt.isoformat() if start_dt else None,
        end_date=end_dt.isoformat() if end_dt else None,
    )

    st.caption(f"Showing {len(records)} matching assessment record(s).")

    if not records:
        render_html(
            """
            <div class="hm-empty-state">
                <div style="font-weight:700;color:#355747;">No assessment records match your filters.</div>
            </div>
            """
        )
        return

    df = pd.DataFrame(
        [
            {
                "Assessment ID": r["id"],
                "Patient Name": r["patient_name"],
                "Patient Email": r["patient_email"],
                "Assessment Date": format_display_date(r["created_at"]),
                "Symptoms": ", ".join(s.title() for s in r["symptoms"]),
                "Duration": r["duration"],
                "Urgency Category": r["urgency_category"],
            }
            for r in records
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("#### Review Complete Report")
    for r in records[:25]:
        syms = ", ".join(s.title() for s in r["symptoms"])
        c1, c2 = st.columns([4.3, 1.2], vertical_alignment="center")
        with c1:
            render_html(
                f"""
                <div class="hm-card-soft" style="padding:0.65rem 0.9rem;margin-bottom:0.35rem;">
                    <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;">
                        <strong style="color:{COLOR_FOREST};">
                            #{r["id"]} — {html.escape(r["patient_name"])} ({html.escape(r["patient_email"])})
                        </strong>
                        {urgency_pill_html(r["urgency_category"])}
                    </div>
                    <div style="font-size:0.83rem;color:{COLOR_SECONDARY};margin-top:0.2rem;">
                        {html.escape(format_display_date(r["created_at"]))}
                        &nbsp;•&nbsp; {html.escape(syms)} ({html.escape(r["duration"])})
                    </div>
                </div>
                """
            )
        with c2:
            if st.button("View Details", key=f"adm_rec_view_{r['id']}", use_container_width=True):
                st.session_state["admin_selected_record_id"] = int(r["id"])
                st.rerun()


def _render_admin_analytics(db: HealthMateDB, user: dict[str, Any]) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">Analytics &amp; Trends</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Real-time charts calculated directly from saved SQLite records.
            </p>
        </div>
        """
    )

    data = db.get_analytics_data(user["role"])

    # Urgency Distribution + Daily Trends
    col_left, col_right = st.columns(2)
    with col_left:
        with st.container(border=True):
            st.markdown("#### Urgency Category Distribution")
            dist_df = pd.DataFrame(data["urgency_distribution"])
            if dist_df["count"].sum() == 0:
                st.info("No assessment data available yet.")
            else:
                color_scale = alt.Scale(
                    domain=["EMERGENCY", "NEEDS MEDICAL CONSULTATION", "GENERAL GUIDANCE"],
                    range=[COLOR_EMERGENCY, COLOR_AMBER, COLOR_FOREST],
                )
                chart = (
                    alt.Chart(dist_df)
                    .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                    .encode(
                        x=alt.X("category:N", title="Urgency Category", sort=None, axis=alt.Axis(labelAngle=-12)),
                        y=alt.Y("count:Q", title="Assessments", axis=alt.Axis(tickMinStep=1)),
                        color=alt.Color("category:N", scale=color_scale, legend=None),
                        tooltip=["category", "count"],
                    )
                    .properties(height=280)
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart, use_container_width=True)

    with col_right:
        with st.container(border=True):
            st.markdown("#### Daily Assessment Trends")
            daily_df = pd.DataFrame(data["daily_assessments"])
            if daily_df.empty:
                st.info("No assessment records yet.")
            else:
                chart = (
                    alt.Chart(daily_df)
                    .mark_line(point=True, color=COLOR_FOREST, strokeWidth=2.5)
                    .encode(
                        x=alt.X("date:N", title="Date"),
                        y=alt.Y("assessments:Q", title="Assessments", axis=alt.Axis(tickMinStep=1)),
                        tooltip=["date", "assessments"],
                    )
                    .properties(height=280)
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart, use_container_width=True)

    col_w, col_m = st.columns(2)
    with col_w:
        with st.container(border=True):
            st.markdown("#### Weekly Assessment Trends")
            weekly_df = pd.DataFrame(data["weekly_assessments"])
            if weekly_df.empty:
                st.info("No weekly assessment data yet.")
            else:
                chart = (
                    alt.Chart(weekly_df)
                    .mark_bar(color=COLOR_SAGE, cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                    .encode(
                        x=alt.X("week:N", title="ISO Week"),
                        y=alt.Y("assessments:Q", title="Assessments", axis=alt.Axis(tickMinStep=1)),
                        tooltip=["week", "assessments"],
                    )
                    .properties(height=250)
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart, use_container_width=True)

    with col_m:
        with st.container(border=True):
            st.markdown("#### Monthly Assessment Trends")
            monthly_df = pd.DataFrame(data["monthly_assessments"])
            if monthly_df.empty:
                st.info("No monthly assessment data yet.")
            else:
                chart = (
                    alt.Chart(monthly_df)
                    .mark_bar(color=COLOR_FOREST, cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                    .encode(
                        x=alt.X("month:N", title="Month"),
                        y=alt.Y("assessments:Q", title="Assessments", axis=alt.Axis(tickMinStep=1)),
                        tooltip=["month", "assessments"],
                    )
                    .properties(height=250)
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart, use_container_width=True)

    with st.container(border=True):
        st.markdown("#### Patient Registration Trends")
        reg_df = pd.DataFrame(data["patient_registrations"])
        if reg_df.empty:
            st.info("No patient registrations yet.")
        else:
            chart = (
                alt.Chart(reg_df)
                .mark_area(
                    line={"color": COLOR_FOREST, "strokeWidth": 2.2},
                    color=COLOR_SAGE,
                    opacity=0.45,
                )
                .encode(
                    x=alt.X("date:N", title="Registration Date"),
                    y=alt.Y("registrations:Q", title="New Patients", axis=alt.Axis(tickMinStep=1)),
                    tooltip=["date", "registrations"],
                )
                .properties(height=250)
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart, use_container_width=True)


def _render_admin_profile(
    db: HealthMateDB,
    user: dict[str, Any],
    logout: Callable[[], None],
) -> None:
    render_html(
        f"""
        <div class="hm-card" style="background:#FFFFFF;border-left:6px solid {COLOR_FOREST};">
            <h1 style="margin:0 0 0.3rem 0;font-size:1.75rem;">Admin Profile</h1>
            <p style="margin:0;color:{COLOR_SECONDARY};font-size:0.95rem;">
                Manage your administrator account details and session.
            </p>
        </div>
        """
    )

    render_html(
        f"""
        <div class="hm-info-grid">
            <div class="hm-info-box">
                <div class="hm-info-label">Account Role</div>
                <div class="hm-info-value">{html.escape(user["role"])}</div>
            </div>
            <div class="hm-info-box">
                <div class="hm-info-label">Account Created</div>
                <div class="hm-info-value">{html.escape(format_display_date(user["created_at"]))}</div>
            </div>
        </div>
        """
    )

    with st.container(border=True):
        with st.form("admin_profile_form"):
            new_name = st.text_input("Admin Name", value=user["full_name"])
            new_email = st.text_input("Admin Email", value=user["email"])
            save_clicked = st.form_submit_button("Update Profile", type="primary")

        if save_clicked:
            ok, errors, _updated = update_profile(
                db,
                st.session_state.get("session_token"),
                new_name,
                new_email,
            )
            if ok:
                st.success("Administrator profile updated.")
                st.rerun()
            else:
                for err in errors:
                    st.error(err)

        st.divider()
        if st.button("Secure Logout", key="adm_prof_logout", use_container_width=False):
            logout()
