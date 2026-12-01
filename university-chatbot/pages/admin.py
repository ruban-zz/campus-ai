"""Campus AI — administrative portal."""

from __future__ import annotations

import html
import json
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytz
import streamlit as st

from database import (
    add_faq,
    admin_needs_password_change,
    change_admin_password,
    clear_login_failures,
    delete_faq,
    delete_old_users,
    export_chat_data,
    get_admin_profile,
    get_audit_log,
    get_chat_history,
    get_chat_summary,
    get_course_data,
    get_course_inquiry_stats,
    get_faq,
    get_feedback,
    get_model_config,
    get_user_stats,
    get_users_sessions,
    init_database,
    invalidate_admin_session,
    login_lock_remaining,
    record_login_failure,
    save_audit_log,
    update_course_data,
    update_model_config,
    verify_admin,
    verify_admin_session,
)
from ui.theme import (
    BORDER,
    CHAMPAGNE,
    INK,
    MUTED,
    SURFACE,
    SURFACE_HIGH,
    SURFACE_LOW,
    apply_theme,
    brand,
    kpi,
    nav,
    nav_link,
    pill,
)

# Must be the first Streamlit command.
st.set_page_config(
    page_title="Campus AI · Admin",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme(admin=True)
init_database()

# Chart and card tokens. The aliases keep the section renderers readable.
DARK_INK = SURFACE
DARK_PANEL = SURFACE_LOW
DARK_CHALK = INK
DARK_MUTED = MUTED
DARK_MARIGOLD = CHAMPAGNE
DARK_RULE = BORDER

ADMIN_CSS = """
.admin-header { display:flex; align-items:center; justify-content:space-between; gap:16px;
  padding-bottom:16px; border-bottom:1px solid var(--border); margin-bottom:22px; }
.admin-header h1 { font-family:'Playfair Display', serif; font-size:1.8rem; margin:0; color:var(--ink); }
.sidebar-section { margin-bottom:4px; }
.sidebar-header { font-size:10px; letter-spacing:.14em; text-transform:uppercase;
  color:var(--champagne); font-weight:700; margin:8px 0 6px; }
.metric-card { background:var(--surface-low); border:1px solid var(--border); border-radius:14px;
  padding:16px 18px; }
.metric-value { font-family:'Playfair Display', serif; font-size:1.8rem; color:var(--ink);
  line-height:1; }
.metric-label { font-size:10.5px; letter-spacing:.08em; text-transform:uppercase;
  color:var(--muted); font-weight:700; margin-top:8px; }
.rb-auth-wrap { max-width:460px; margin:6vh auto 0; }
"""
st.markdown(f"<style>{ADMIN_CSS}</style>", unsafe_allow_html=True)


def show_login():
    # Keep the sign-in screen clean: no navigation rail, just the card.
    st.markdown(
        "<style>section[data-testid='stSidebar']{display:none !important}"
        "[data-testid='stExpandSidebarButton']{display:none !important}"
        ".st-key-login_card{max-width:480px;margin:2vh auto 2vh;background:#FFFFFF;"
        "border:1px solid var(--border);border-radius:16px;padding:26px 30px 18px;"
        "box-shadow:0 18px 50px -28px rgba(36,36,36,.28)}"
        ".st-key-login_card [data-testid='stForm']{border:none;padding:0}"
        ".st-key-login_card h1{margin:6px 0 4px !important;font-size:1.95rem !important}"
        ".st-key-login_card .rb-eyebrow{font-size:9.5px}"
        ".st-key-login_card [data-testid='stVerticalBlock']{gap:.6rem}"
        "</style>",
        unsafe_allow_html=True,
    )

    with st.container(key="login_card"):
        st.markdown(
            '<div style="text-align:center;margin:0 0 18px">'
            '<div class="rb-eyebrow">Secure Administrative Portal</div>'
            '<h1 style="font-size:2.15rem;margin:10px 0 8px">Administrative Access</h1>'
            '<p style="color:var(--muted);font-size:13.5px;margin:0">'
            "Sign in to manage the Campus AI assistant, courses and knowledge base.</p>"
            "</div>",
            unsafe_allow_html=True,
        )

        flash = st.session_state.pop("login_flash", None)
        if flash:
            st.success(flash)

        with st.form("login_form"):
            username = st.text_input(
                "Username", key="login_username", placeholder="campus_admin"
            )
            password = st.text_input(
                "Password", type="password", key="login_password", placeholder="••••••••"
            )
            submit = st.form_submit_button(
                "Authenticate & Access Dashboard",
                type="primary",
                width="stretch",
                key="login_submit",
            )

            if submit:
                username = (username or "").strip()
                locked = login_lock_remaining(username)
                if locked:
                    save_audit_log("login_locked", username, "blocked")
                    st.error(
                        "Too many failed attempts. Try again in "
                        f"{max(1, locked // 60)} minute(s)."
                    )
                elif not username or not password:
                    st.error("Enter both your username and password.")
                else:
                    session_token = verify_admin(username, password)
                    if session_token:
                        st.session_state["admin_session_token"] = session_token
                        st.session_state["admin_username"] = username
                        save_audit_log("login", username, "success")
                        st.rerun()
                    else:
                        save_audit_log("login_failed", username, "failed")
                        st.error("Invalid credentials. Please try again.")

        with st.expander("Change password"):
            with st.form("change_password_form"):
                cp_username = st.text_input("Username", key="cp_user")
                current_pw = st.text_input(
                    "Current password", type="password", key="cp_cur"
                )
                new_pw = st.text_input("New password", type="password", key="cp_new")
                confirm_pw = st.text_input(
                    "Confirm new password", type="password", key="cp_conf"
                )
                st.caption("Use at least 8 characters. Existing sessions are signed out.")
                change_submit = st.form_submit_button(
                    "Update password", width="stretch", key="cp_submit"
                )

                if change_submit:
                    cp_username = (cp_username or "").strip()
                    if new_pw != confirm_pw:
                        st.error("The new passwords do not match.")
                    elif len(new_pw) < 8:
                        st.error("The password is too short (minimum 8 characters).")
                    elif len(new_pw.encode("utf-8")) > 72:
                        st.error("The password is too long (maximum 72 bytes).")
                    elif change_admin_password(cp_username, current_pw, new_pw):
                        save_audit_log("password_change", cp_username, "success")
                        clear_login_failures(cp_username)
                        st.success("Password updated. Sign in with the new password.")
                    else:
                        save_audit_log("password_change_failed", cp_username, "failed")
                        st.error(
                            "The username or current password is incorrect, or the "
                            "new password is invalid."
                        )

        st.markdown(
            '<div class="rb-auth-foot">Protected area · all activity is logged<br>'
            "Campus AI · Office of Academic Affairs</div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        nav(
            nav_link("/", "Back to chat", icon_name="chat"),
            nav_link("/Home", "Home", icon_name="school"),
            align="center",
        ),
        unsafe_allow_html=True,
    )


def show_admin_dashboard():
    admin_username = st.session_state.get("admin_username", "Admin")
    safe_admin = html.escape(str(admin_username))

    with st.sidebar:
        st.markdown(brand(), unsafe_allow_html=True)
        st.markdown('<div class="sidebar-header">Navigate</div>', unsafe_allow_html=True)
        st.markdown(
            nav(
                nav_link("/", "Chat", icon_name="chat"),
                nav_link("/Home", "Home", icon_name="school"),
                align="flex-start",
            ),
            unsafe_allow_html=True,
        )
        st.markdown('<div class="sidebar-header">Workspace</div>', unsafe_allow_html=True)
        page = st.radio(
            "Navigation Menu",
            [
                "Overview",
                "Chat Analytics",
                "Course Management",
                "FAQ/KB",
                "Users",
                "Settings",
                "Health",
            ],
            label_visibility="collapsed",
            key="admin_nav",
        )
        st.markdown(
            '<div style="height:1px;background:#3A3A3A;margin:12px 0 10px"></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div style="font-size:11px;color:#A9A39A;line-height:1.7">Signed in as<br>'
            f'<span style="color:#FFFFFF;font-weight:600">{safe_admin}</span></div>',
            unsafe_allow_html=True,
        )
        action_logout, action_refresh = st.columns(2)
        with action_logout:
            if st.button("Log out", key="admin_logout", width="stretch"):
                invalidate_admin_session(st.session_state.get("admin_session_token"))
                st.session_state["admin_session_token"] = None
                st.session_state.pop("admin_username", None)
                st.session_state["login_flash"] = "You have been signed out."
                save_audit_log("logout", admin_username, "success")
                st.rerun()
        with action_refresh:
            if st.button("Refresh", key="admin_refresh", width="stretch"):
                st.cache_data.clear()
                st.rerun()

    ai_online, _, ai_model = _backend_status()
    status = (
        pill(f"AI online · {ai_model}") if ai_online else pill("AI offline", "bad")
    )
    st.markdown(
        '<div class="admin-header">'
        '<div><div class="rb-eyebrow">Campus AI · Admin</div>'
        "<h1>Administration</h1></div>"
        '<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">'
        f"{status}"
        f'<span style="font-size:12px;color:var(--muted)">{safe_admin}</span>'
        "</div></div>",
        unsafe_allow_html=True,
    )

    if admin_needs_password_change(admin_username):
        st.warning(
            "The default password is still active. Open Settings → Security and "
            "change it before sharing this app."
        )

    admin_flash = st.session_state.pop("admin_flash", None)
    if admin_flash:
        st.success(admin_flash)

    if page == "Overview":
        show_overview()
    elif page == "Chat Analytics":
        show_chat_analytics()
    elif page == "Course Management":
        show_course_management()
    elif page == "FAQ/KB":
        show_faq_kb()
    elif page == "Users":
        show_users()
    elif page == "Settings":
        show_settings()
    elif page == "Health":
        show_health()


def _kpi_card(label, value, subtitle="", help_text=""):
    """Render an Academic Luxury KPI card."""
    return kpi(label, value, "activity", subtitle)


@st.cache_data(ttl=60, show_spinner=False)
def _backend_status() -> tuple[bool, str, str]:
    """Cheap, cached backend probe for the dashboard header."""
    from core.llm import resolve_backend

    backend = resolve_backend()
    return backend.available, backend.label, backend.model


def _marigold_pill(text):
    """Render a champagne accent pill."""
    return pill(text)


def _transparent_chart(fig, height=320):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=DARK_CHALK,
        height=height,
        margin=dict(t=20, b=30, l=30, r=30),
        xaxis=dict(gridcolor=DARK_RULE, zeroline=False),
        yaxis=dict(gridcolor=DARK_RULE, zeroline=False),
    )
    return fig


def show_overview():
    st.header("Overview")
    stats = get_user_stats()
    course_stats = get_course_inquiry_stats()

    st.markdown("### Key Performance Indicators")
    kpis = [
        _kpi_card("Total Users", stats.get("total_users", 0)),
        _kpi_card("Active Today", stats.get("active_today", 0)),
        _kpi_card("New Today", stats.get("new_users_today", 0)),
        _kpi_card("Returning", stats.get("returning_users", 0)),
        _kpi_card("Active This Week", stats.get("active_this_week", 0)),
        _kpi_card("Active This Month", stats.get("active_this_month", 0)),
    ]
    for start in (0, 3):
        row = st.columns(3)
        for column, card in zip(row, kpis[start : start + 3]):
            with column:
                st.markdown(card, unsafe_allow_html=True)

    st.markdown("### Course Inquiry Distribution")
    labels = course_stats.get("labels") or []
    values = course_stats.get("values") or []
    if labels and values:
        peak = max(values)
        fig = go.Figure(
            data=[
                go.Pie(
                    values=values,
                    labels=labels,
                    hole=0.4,
                    marker_colors=[
                        DARK_MARIGOLD if value == peak else SURFACE_HIGH
                        for value in values
                    ],
                )
            ]
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color=DARK_CHALK,
            height=400,
            showlegend=True,
            margin=dict(t=20, b=20, l=20, r=20),
        )
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No course inquiries yet. Ask Campus AI about a program to populate this chart.")

    st.markdown("### Daily Active Users (Last 7 Days)")
    daily = stats.get("daily_active_users") or []
    if daily:
        dates = [d.get("date", "") for d in daily]
        counts = [d.get("count", 0) for d in daily]
        fig2 = go.Figure()
        fig2.add_trace(
            go.Scatter(
                x=dates,
                y=counts,
                mode="lines+markers",
                line=dict(color=DARK_MARIGOLD, width=2),
                marker=dict(color=DARK_CHALK, size=6),
                fillcolor="rgba(180,154,117,.18)",
                fill="tozeroy",
                name="DAU",
            )
        )
        _transparent_chart(fig2, height=300)
        fig2.update_layout(xaxis_title="Date", yaxis_title="Active Users")
        st.plotly_chart(fig2, width="stretch")
    else:
        st.info("No activity data yet.")

    st.markdown("### Chat Analytics Date Range")
    ist_today = datetime.now(pytz.timezone("Asia/Kolkata")).date()
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input(
            "Start Date", ist_today - timedelta(days=30), key="ov_start"
        )
    with col2:
        end_date = st.date_input("End Date", ist_today, key="ov_end")

    if start_date > end_date:
        st.error("The start date must be on or before the end date.")
        summary = {"messages": 0, "unique_users": 0, "active_days": 0, "top_questions": []}
    else:
        summary = get_chat_summary(start_date, end_date)

    with st.expander("Chat Metrics", expanded=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Messages", summary.get("messages", 0))
        with c2:
            st.metric("Unique Chatters", summary.get("unique_users", 0))
        with c3:
            st.metric("Active Days", summary.get("active_days", 0))

        st.markdown("#### Top Questions")
        top = summary.get("top_questions") or []
        if top:
            for item in top:
                raw_q = str(item.get("question") or "")
                question = raw_q[:80] + ("…" if len(raw_q) > 80 else "")
                st.caption(f"• {question} ({item.get('count', 0)} times)")
        else:
            st.info("No chat history available for this range.")


def show_chat_analytics():
    st.header("Chat Analytics")

    col1, col2 = st.columns(2)
    with col1:
        a_start = st.date_input(
            "Start Date",
            datetime.now(pytz.timezone("Asia/Kolkata")).date() - timedelta(days=30),
            key="ac_start",
            help="IST",
        )
    with col2:
        a_end = st.date_input(
            "End Date",
            datetime.now(pytz.timezone("Asia/Kolkata")).date(),
            key="ac_end",
            help="IST",
        )

    if a_start > a_end:
        st.error("The start date must be on or before the end date.")
        return

    chats = get_chat_history(limit=500)
    df = pd.DataFrame(chats)
    if df.empty or "timestamp" not in df.columns:
        st.info("No chat history available for the selected date range.")
        return

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], errors="coerce", utc=True
    ).dt.tz_convert("Asia/Kolkata")
    df["date"] = df["timestamp"].dt.date
    mask = (df["date"] >= a_start) & (df["date"] <= a_end)
    fdf = df.loc[mask].sort_values("timestamp", ascending=False)
    if fdf.empty:
        st.info("No chat history available for the selected date range.")
        return

    st.markdown("### Recent Conversations")
    search_q = st.text_input(
        "Search conversations",
        placeholder="Type to filter...",
        key="analytics_search",
    )

    display_df = fdf.reindex(columns=["timestamp", "user_message", "bot_response"]).copy()
    display_df["user_message"] = display_df["user_message"].fillna("")
    display_df["bot_response"] = display_df["bot_response"].fillna("")
    if search_q:
        needle = search_q.lower()
        display_df = display_df[
            display_df["user_message"]
            .str.lower()
            .str.contains(needle, na=False, regex=False)
        ]

    st.dataframe(
        display_df.head(80),
        column_config={
            "timestamp": st.column_config.DatetimeColumn(
                "Time", format="MMM DD, HH:mm"
            ),
            "user_message": st.column_config.TextColumn("You", width="large"),
            "bot_response": st.column_config.TextColumn("Assistant", width="large"),
        },
        height=600,
        hide_index=True,
    )

    st.markdown("### Export Data")
    col1, col2 = st.columns(2)
    export_df = fdf.drop(columns=["_id"], errors="ignore")
    with col1:
        csv = export_df.to_csv(index=False)
        st.download_button(
            "Export CSV",
            csv,
            "chat_analytics.csv",
            "text/csv",
            width="stretch",
        )
    with col2:
        json_data = export_df.to_json(orient="records", date_format="iso")
        st.download_button(
            "Export JSON",
            json_data,
            "chat_analytics.json",
            "application/json",
            width="stretch",
        )

    st.markdown("### Feedback Summary")
    feedback = get_feedback(limit=100)
    if feedback:
        pos = sum(1 for f in feedback if f.get("rating") == "positive")
        neg = sum(1 for f in feedback if f.get("rating") == "negative")
        st.progress(pos / max(1, len(feedback)))
        st.caption(f"Positive: {pos} · Negative: {neg} · Total: {len(feedback)}")
    else:
        st.info("No feedback recorded yet.")


def _reset_course_form():
    for key in (
        "course_name",
        "course_duration",
        "course_fees",
        "course_semesters",
        "course_subjects",
        "course_edit_original",
    ):
        st.session_state.pop(key, None)


def _course_form_defaults():
    st.session_state.setdefault("course_name", "")
    st.session_state.setdefault("course_duration", "4 years")
    st.session_state.setdefault("course_fees", "60,000 INR per semester")
    st.session_state.setdefault("course_semesters", 8)
    st.session_state.setdefault("course_subjects", "")


def show_course_management():
    st.header("Course Management")
    admin_username = st.session_state.get("admin_username", "Admin")
    courses = get_course_data()

    st.markdown("### Current Course Configuration")
    for course_name, course_data in courses.items():
        info = course_data if isinstance(course_data, dict) else {}
        subjects_map = info.get("subjects") if isinstance(info.get("subjects"), dict) else {}
        subjects = subjects_map.get("Sem 1", []) if isinstance(subjects_map, dict) else []
        with st.expander(str(course_name)):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**Duration:** {info.get('duration', 'N/A')}")
                st.markdown(f"**Fees:** {info.get('fees', 'N/A')}")
                st.markdown(f"**Semesters:** {info.get('semesters', 'N/A')}")
            with c2:
                st.markdown(f"**Subjects:** {', '.join(map(str, subjects)) or '—'}")
                if st.button(
                    f"Edit {course_name}",
                    key=f"edit_{course_name}",
                    width="stretch",
                ):
                    st.session_state["course_name"] = str(course_name)
                    st.session_state["course_duration"] = str(
                        info.get("duration", "4 years")
                    )
                    st.session_state["course_fees"] = str(
                        info.get("fees", "60,000 INR per semester")
                    )
                    try:
                        st.session_state["course_semesters"] = int(
                            info.get("semesters") or 8
                        )
                    except (TypeError, ValueError):
                        st.session_state["course_semesters"] = 8
                    st.session_state["course_subjects"] = ", ".join(map(str, subjects))
                    st.session_state["course_edit_original"] = str(course_name)
                    st.rerun()

    st.markdown("### Add / Edit Course")
    original = st.session_state.get("course_edit_original")
    if original:
        st.caption(f"Editing **{original}**. Change the name to rename the course.")
        if st.button("Cancel edit", key="course_cancel", width="content"):
            _reset_course_form()
            st.rerun()

    _course_form_defaults()
    with st.form("course_form", clear_on_submit=False):
        cname = st.text_input("Course Name", key="course_name")
        duration = st.text_input("Duration", key="course_duration")
        fees = st.text_input("Fees per Semester", key="course_fees")
        semesters = st.number_input(
            "Number of Semesters",
            min_value=1,
            max_value=20,
            step=1,
            key="course_semesters",
        )
        subjects_raw = st.text_area(
            "Sem 1 Subjects (comma separated)",
            key="course_subjects",
            height=100,
        )
        submitted = st.form_submit_button(
            "Save Course", width="stretch", key="course_submit"
        )

        if submitted:
            cname = (cname or "").strip()
            duration = (duration or "").strip()
            fees = (fees or "").strip()
            if not cname:
                st.error("Enter a course name.")
            elif not duration:
                st.error("Enter a duration.")
            else:
                original = st.session_state.get("course_edit_original")
                all_courses = dict(courses)
                original_data = {}
                if original and original in all_courses:
                    raw_orig = (
                        all_courses.pop(original)
                        if original != cname
                        else all_courses.get(original, {})
                    )
                    if isinstance(raw_orig, dict):
                        original_data = raw_orig
                target_data = all_courses.get(cname, {})
                if not isinstance(target_data, dict):
                    target_data = {}
                existing = {**original_data, **target_data}
                subjects = [
                    item.strip()
                    for item in (subjects_raw or "").split(",")
                    if item.strip()
                ]
                merged_subjects = dict(existing.get("subjects") or {})
                if subjects or "Sem 1" in merged_subjects or not merged_subjects:
                    merged_subjects["Sem 1"] = subjects
                all_courses[cname] = {
                    **existing,
                    "duration": duration,
                    "fees": fees,
                    "semesters": int(semesters),
                    "subjects": merged_subjects,
                }
                if update_course_data(all_courses):
                    save_audit_log("course_update", admin_username, "success")
                    st.session_state["admin_flash"] = (
                        f"Course '{cname}' saved successfully."
                    )
                    _reset_course_form()
                    st.rerun()
                else:
                    st.error("The course could not be saved. Check the data store and retry.")

    st.markdown("### Import / Export")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Export Current Courses**")
        st.download_button(
            "Download JSON",
            json.dumps(courses, indent=2, default=str),
            file_name="courses.json",
            mime="application/json",
            width="stretch",
        )
    with col2:
        st.markdown("**Import Courses**")
        upfile = st.file_uploader(
            "Upload courses.json", type=["json"], key="course_upload"
        )
        if upfile is not None:
            upload_id = f"{upfile.name}:{upfile.size}"
            if st.session_state.get("last_course_upload") != upload_id:
                try:
                    imported = json.load(upfile)
                    if isinstance(imported, dict) and isinstance(
                        imported.get("courses"), dict
                    ):
                        imported = imported["courses"]
                    if not isinstance(imported, dict):
                        raise ValueError("the file must contain a JSON object")
                    clean = {
                        str(key): value
                        for key, value in imported.items()
                        if isinstance(value, dict)
                    }
                    if not clean:
                        raise ValueError("no course objects were found")
                    all_courses = dict(courses)
                    all_courses.update(clean)
                    if update_course_data(all_courses):
                        st.session_state["last_course_upload"] = upload_id
                        save_audit_log("course_import", admin_username, "success")
                        st.session_state["admin_flash"] = (
                            f"Imported {len(clean)} course(s)."
                        )
                        st.rerun()
                    else:
                        st.error("The import could not be saved.")
                except Exception as exc:
                    st.error(f"Could not import that file: {exc}")


def show_faq_kb():
    st.header("FAQ / Knowledge Base")
    admin_username = st.session_state.get("admin_username", "Admin")

    st.markdown("### Existing FAQs")
    faqs = get_faq()
    if faqs:
        for idx, faq in enumerate(faqs):
            question = str(faq.get("question") or "").strip()
            answer = str(faq.get("answer") or "").strip()
            faq_id = faq.get("_id") or faq.get("id")
            label = f"Q: {question[:60]}{'...' if len(question) > 60 else ''}"
            with st.expander(label):
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.markdown(f"**Question:** {question}")
                    st.markdown(f"**Answer:** {answer}")
                with c2:
                    if st.button(
                        "Delete",
                        key=f"del_faq_{faq_id}_{idx}",
                        width="stretch",
                    ):
                        if delete_faq(faq_id):
                            save_audit_log("faq_delete", admin_username, "success")
                            st.session_state["admin_flash"] = "FAQ deleted."
                            st.rerun()
                        else:
                            st.error("The FAQ could not be deleted.")
    else:
        st.info("No FAQs yet.")

    st.markdown("### Add New FAQ")
    with st.form("add_faq_form", clear_on_submit=True):
        question = st.text_input(
            "Question",
            key="new_faq_question",
            placeholder="e.g., What is the B.Tech duration?",
        )
        answer = st.text_area(
            "Answer",
            key="new_faq_answer",
            placeholder="e.g., B.Tech is a four-year, eight-semester program.",
        )
        add_submit = st.form_submit_button(
            "Add FAQ", width="stretch", key="add_faq_submit"
        )

        if add_submit:
            question = (question or "").strip()
            answer = (answer or "").strip()
            if not question or not answer:
                st.error("Enter both a question and an answer.")
            elif add_faq(question, answer, admin_username):
                save_audit_log("faq_add", admin_username, "success")
                st.session_state["admin_flash"] = "FAQ added successfully."
                st.rerun()
            else:
                st.error("The FAQ could not be saved.")

    st.markdown("### Prompt Injection Settings")
    st.caption(
        "FAQs are injected into the AI prompt to improve course-specific answers."
    )
    config = get_model_config()
    with st.form("faq_settings_form"):
        faq_toggle = st.checkbox(
            "Enable FAQ injection",
            value=bool(config.get("faq_injection", True)),
            key="faq_injection_toggle",
        )
        if st.form_submit_button(
            "Save FAQ settings", width="stretch", key="faq_settings_submit"
        ):
            if update_model_config({"faq_injection": faq_toggle}):
                save_audit_log("faq_settings_update", admin_username, "success")
                st.session_state["admin_flash"] = "FAQ settings saved."
                st.rerun()
            else:
                st.error("The FAQ setting could not be saved.")


def _day(value):
    """Normalise a datetime or ISO string to a date."""
    if not value:
        return None
    if hasattr(value, "date"):
        try:
            return value.date()
        except Exception:
            return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _parse_timestamp_cell(value):
    """Parse naive or tz-aware timestamps cleanly into naive datetimes."""
    if value is None or value == "":
        return pd.NaT
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None)
    except ValueError:
        return pd.to_datetime(value, errors="coerce")


def show_users():
    st.header("User Management")
    admin_username = st.session_state.get("admin_username", "Admin")
    sessions = get_users_sessions(limit=200)

    if sessions:
        c1, c2, c3 = st.columns(3)
        total = len(sessions)
        today = datetime.now().date()
        active_today = sum(1 for s in sessions if _day(s.get("last_active")) == today)
        new_today = sum(1 for s in sessions if _day(s.get("created_at")) == today)
        with c1:
            st.metric("Total Users", total)
        with c2:
            st.metric("Active Today", active_today)
        with c3:
            st.metric("New Today", new_today)

    st.markdown("### User Sessions")
    if sessions:
        df = pd.DataFrame(sessions).reindex(
            columns=["user_id", "created_at", "last_active", "access_count"]
        )
        for column in ("created_at", "last_active"):
            df[column] = pd.to_datetime(
                df[column].map(_parse_timestamp_cell), errors="coerce"
            )
        st.dataframe(
            df.head(100),
            column_config={
                "user_id": st.column_config.TextColumn("User ID", width="small"),
                "created_at": st.column_config.DatetimeColumn(
                    "Created", format="MMM DD, HH:mm"
                ),
                "last_active": st.column_config.DatetimeColumn(
                    "Last Active", format="MMM DD, HH:mm"
                ),
                "access_count": st.column_config.NumberColumn(
                    "Accesses", width="small"
                ),
            },
            height=400,
        )

        st.markdown("#### Bulk Actions")
        with st.expander("Delete old sessions"):
            days = st.number_input(
                "Delete sessions older than (days)",
                min_value=1,
                max_value=3650,
                value=30,
                key="delete_days",
            )
            if st.button(
                "Delete",
                key="delete_sessions",
                width="stretch",
            ):
                removed = delete_old_users(int(days))
                save_audit_log("users_pruned", admin_username, "success")
                st.session_state["admin_flash"] = f"Deleted {removed} session(s)."
                st.rerun()
    else:
        st.info("No user session data available.")


def _safe_float(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def show_settings():
    st.header("Settings")
    admin_username = st.session_state.get("admin_username", "Admin")
    current_config = get_model_config()

    st.markdown("### Model Configuration")
    with st.form("model_config_form"):
        ollama_host = st.text_input(
            "Ollama Host URL",
            value=str(current_config.get("ollama_host", "http://localhost:11434")),
            help="e.g., http://localhost:11434 or https://ollama.com",
            key="settings_ollama_host",
        )
        ollama_model = st.text_input(
            "Model Name",
            value=str(current_config.get("ollama_model", "qwen3:1.7b")),
            help="e.g., qwen3:1.7b, llama3, mistral",
            key="settings_ollama_model",
        )
        temperature = st.slider(
            "Temperature",
            0.0,
            1.0,
            min(1.0, max(0.0, _safe_float(current_config.get("temperature"), 0.4))),
            0.1,
            help="Lower is more deterministic; higher is more creative.",
            key="settings_temperature",
        )
        max_tokens = st.number_input(
            "Max Tokens",
            min_value=64,
            max_value=8192,
            value=min(8192, max(64, _safe_int(current_config.get("max_tokens"), 1000))),
            step=64,
            help="Maximum response length passed to Ollama as num_predict.",
            key="settings_max_tokens",
        )
        save_model = st.form_submit_button(
            "Save Model Config", width="stretch", key="model_config_submit"
        )

        if save_model:
            host = (ollama_host or "").strip().rstrip("/")
            model = (ollama_model or "").strip()
            if not host.startswith(("http://", "https://")):
                st.error("The Ollama host must start with http:// or https://.")
            elif not model:
                st.error("Enter a model name.")
            elif update_model_config(
                {
                    "ollama_host": host,
                    "ollama_model": model,
                    "temperature": float(temperature),
                    "max_tokens": int(max_tokens),
                }
            ):
                save_audit_log("model_config_update", admin_username, "success")
                st.cache_data.clear()
                st.session_state["admin_flash"] = "Model configuration saved."
                st.rerun()
            else:
                st.error("The model configuration could not be saved.")

    st.markdown("### System Prompt")
    with st.form("system_prompt_form"):
        new_prompt = st.text_area(
            "System Prompt",
            value=str(current_config.get("system_prompt", "")),
            height=260,
            help="Appended to Campus AI's built-in admissions instructions.",
            key="settings_system_prompt",
        )
        if st.form_submit_button(
            "Save System Prompt", width="stretch", key="system_prompt_submit"
        ):
            if update_model_config({"system_prompt": new_prompt.strip()}):
                save_audit_log("system_prompt_update", admin_username, "success")
                st.cache_data.clear()
                st.session_state["admin_flash"] = "System prompt saved."
                st.rerun()
            else:
                st.error("The system prompt could not be saved.")

    st.markdown("### Welcome Message")
    with st.form("welcome_form"):
        welcome = st.text_input(
            "Welcome Message (shown on new chats)",
            value=str(current_config.get("welcome_message", "")),
            key="settings_welcome",
        )
        if st.form_submit_button(
            "Save Welcome Message", width="stretch", key="welcome_submit"
        ):
            if update_model_config({"welcome_message": welcome.strip()}):
                save_audit_log("welcome_message_update", admin_username, "success")
                st.cache_data.clear()
                st.session_state["admin_flash"] = "Welcome message updated."
                st.rerun()
            else:
                st.error("The welcome message could not be saved.")

    st.markdown("### Example Questions")
    examples = current_config.get("example_questions", [])
    if isinstance(examples, str):
        examples = examples.splitlines()
    if not isinstance(examples, list):
        examples = []
    with st.form("examples_form"):
        new_examples = st.text_area(
            "Example Questions (one per line)",
            value="\n".join(str(item) for item in examples),
            height=180,
            help="Shown in the chat sidebar as quick-start suggestions.",
            key="settings_examples",
        )
        if st.form_submit_button(
            "Save Example Questions", width="stretch", key="examples_submit"
        ):
            items = [
                line.strip() for line in (new_examples or "").splitlines() if line.strip()
            ][:8]
            if update_model_config({"example_questions": items}):
                save_audit_log("examples_update", admin_username, "success")
                st.cache_data.clear()
                st.session_state["admin_flash"] = "Example questions updated."
                st.rerun()
            else:
                st.error("The example questions could not be saved.")

    st.markdown("### Security")
    profile = get_admin_profile(admin_username)
    if not profile.get("password_changed_at"):
        st.warning(
            "The default password is still active. Change it now before exposing "
            "this portal to anyone else."
        )
    else:
        changed = profile.get("password_changed_at")
        if hasattr(changed, "strftime"):
            st.caption(
                f"Password last changed {changed.strftime('%d %b %Y, %H:%M')}. "
                "Sessions expire after 12 hours."
            )

    with st.form("admin_password_form"):
        current_pw = st.text_input(
            "Current password", type="password", key="settings_current_pw"
        )
        new_pw = st.text_input(
            "New password",
            type="password",
            key="settings_new_pw",
            help="At least 8 characters.",
        )
        confirm_pw = st.text_input(
            "Confirm new password", type="password", key="settings_confirm_pw"
        )
        if st.form_submit_button(
            "Change password", width="stretch", key="admin_password_submit"
        ):
            if new_pw != confirm_pw:
                st.error("The new passwords do not match.")
            elif len(new_pw) < 8:
                st.error("The password is too short (minimum 8 characters).")
            elif len(new_pw.encode("utf-8")) > 72:
                st.error("The password is too long (maximum 72 bytes).")
            elif change_admin_password(admin_username, current_pw, new_pw):
                save_audit_log("password_change", admin_username, "success")
                st.session_state["admin_session_token"] = None
                st.session_state.pop("admin_username", None)
                st.session_state["login_flash"] = (
                    "Password updated. Please sign in again."
                )
                st.rerun()
            else:
                st.error(
                    "The current password is incorrect, or the new password is invalid."
                )


def show_health():
    st.header("System Health")

    import database
    from core.llm import resolve_backend

    st.markdown("### Storage")
    if getattr(database, "STORAGE", "local") == "mongodb":
        st.success("MongoDB Atlas · connected")
    else:
        st.warning("MongoDB Atlas unreachable — local fallback store in use")
    st.caption(f"Store: {database.STORAGE_PATH}")
    if getattr(database, "STORAGE", "local") == "local":
        try:
            size_kb = Path(database.STORAGE_PATH).stat().st_size / 1024
            st.caption(f"File size: {size_kb:.1f} KB")
        except OSError:
            st.caption("The store file has not been written yet.")

    st.markdown("### Model backend")
    backend = resolve_backend()
    if backend.available:
        st.success(f"{backend.label} · {backend.model}")
    else:
        st.error(f"{backend.label} · unavailable")
    st.caption(backend.detail)
    if backend.models:
        st.caption("Models: " + ", ".join(backend.models[:8]))

    st.markdown("### Configuration")
    current = get_model_config()
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("Ollama host: " + str(current.get("ollama_host") or "not set"))
    with c2:
        st.info("Model: " + str(current.get("ollama_model") or "not set"))
    with c3:
        mongo_state = "configured" if getattr(database, "MONGO_URI", "") else "missing"
        st.info("MongoDB URI: " + mongo_state)

    st.markdown("### Recent audit log")
    audit = get_audit_log(limit=10)
    if audit:
        for entry in audit:
            stamp = entry.get("timestamp")
            when = (
                stamp.strftime("%d %b %H:%M")
                if hasattr(stamp, "strftime")
                else str(stamp)[:16]
            )
            st.caption(
                f"{when} · {entry.get('action', 'n/a')} by "
                f"{entry.get('user', 'n/a')} · {entry.get('status', 'n/a')}"
            )
    else:
        st.info("No audit log entries yet.")


def admin_page():
    st.session_state.setdefault("admin_session_token", None)
    token = st.session_state.get("admin_session_token")

    if not token or not verify_admin_session(token):
        st.session_state["admin_session_token"] = None
        st.session_state.pop("admin_username", None)
        show_login()
        return

    st.session_state.setdefault("admin_username", "Admin")
    show_admin_dashboard()


admin_page()
