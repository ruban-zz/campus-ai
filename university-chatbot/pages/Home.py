"""Campus University — Campus AI landing page."""

from __future__ import annotations

import html

import streamlit as st

from database import get_course_data, init_database
from ui.theme import (
    apply_theme,
    brand,
    nav,
    nav_link,
    pill,
    section_title,
)

st.set_page_config(
    page_title="Campus University · Campus AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="collapsed",
)

apply_theme()
init_database()

# Keep the landing page free of an empty sidebar rail or expand button.
st.markdown(
    "<style>section[data-testid='stSidebar']{display:none !important}"
    "[data-testid='stExpandSidebarButton']{display:none !important}</style>",
    unsafe_allow_html=True,
)

courses = get_course_data() or {}
program_count = len(courses)
semester_count = 0
for info in courses.values():
    if not isinstance(info, dict):
        continue
    try:
        semester_count += int(info.get("semesters") or 0)
    except (TypeError, ValueError):
        continue

# ------------------------------------------------------------------ header
top_nav = nav(
    nav_link("/", "Campus AI", icon_name="chat"),
    nav_link("/Home", "Home", active=True, icon_name="school"),
    nav_link("/admin", "Admin", icon_name="lock"),
    pill("Admissions open"),
    align="flex-end",
)
st.markdown(
    f'<div class="rb-topbar">{brand()}{top_nav}</div>',
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ hero
st.markdown(
    '<div class="rb-hero">'
    '<div class="rb-eyebrow">Admissions · 2027 intake</div>'
    "<h1>Your future starts<br><em>here.</em></h1>"
    "<p>Explore Campus University's programs, understand the fees and eligibility, "
    "and get straightforward answers from Campus AI — our admissions assistant, "
    "available around the clock.</p>"
    "</div>",
    unsafe_allow_html=True,
)

with st.container(horizontal=True, gap="small"):
    if st.button("Talk to Campus AI", type="primary", width="content"):
        st.switch_page("app.py")
    if st.button("Admin portal", width="content"):
        st.switch_page("pages/admin.py")

st.markdown('<div class="rb-divider"></div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ stats
s1, s2, s3, s4 = st.columns(4)
for column, value, label in (
    (s1, program_count, "Programs on offer"),
    (s2, semester_count, "Semesters mapped"),
    (s3, "24/7", "Campus AI availability"),
    (s4, "4", "Admission steps"),
):
    with column:
        st.markdown(
            f'<div class="rb-stat"><div class="v">{html.escape(str(value))}</div>'
            f'<div class="l">{html.escape(label)}</div></div>',
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------------ programs
st.markdown(
    section_title("Programs", "Live from the admissions catalogue"),
    unsafe_allow_html=True,
)

if courses:
    names = list(courses.keys())
    for start in range(0, len(names), 3):
        row = st.columns(3)
        for column, name in zip(row, names[start : start + 3]):
            info = courses[name] if isinstance(courses[name], dict) else {}
            duration = html.escape(str(info.get("duration", "—")))
            fees = html.escape(str(info.get("fees", "—")))
            semesters = html.escape(str(info.get("semesters", "—")))
            description = html.escape(
                str(info.get("description", "Full-time campus program with studio and lab work."))
            )
            with column:
                st.markdown(
                    f'<div class="rb-course">'
                    f'<div class="kind">Undergraduate</div>'
                    f"<h3>{html.escape(str(name))}</h3>"
                    f"<p>{description}</p>"
                    f'<div class="meta"><span>{duration}</span><span>{semesters} semesters</span></div>'
                    f'<div class="meta" style="border-top:none;padding-top:2px">'
                    f"<span>Tuition</span><span>{fees}</span></div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
else:
    st.info("Course data will appear here once the catalogue is seeded.")

# ------------------------------------------------------------------ process
st.markdown('<div class="rb-divider"></div>', unsafe_allow_html=True)
st.markdown(
    section_title("How admission works", "Four steps, no guesswork"),
    unsafe_allow_html=True,
)

steps = [
    ("01", "Explore", "Compare programs, fees and semester subjects with Campus AI."),
    ("02", "Apply", "Submit the online form with your academic transcripts."),
    ("03", "Review", "The admissions office verifies eligibility within five working days."),
    ("04", "Enrol", "Accept your offer, pay the first instalment and join orientation."),
]
step_columns = st.columns(4)
for column, (number, title, body) in zip(step_columns, steps):
    with column:
        st.markdown(
            f'<div class="rb-card-low" style="height:100%">'
            f'<div class="rb-eyebrow">{number}</div>'
            f'<h3 style="margin:10px 0 8px;font-size:1.15rem">{title}</h3>'
            f'<p style="font-size:12.5px;color:var(--muted);line-height:1.6;margin:0">{body}</p>'
            f"</div>",
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------------ footer
st.markdown('<div class="rb-divider"></div>', unsafe_allow_html=True)
st.markdown(
    '<div style="display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;'
    'font-size:11.5px;color:var(--outline);padding-bottom:20px">'
    "<span>Campus University · Office of Academic Affairs</span>"
    "<span>admissions@campus.edu · +91 1800 000 000</span>"
    "</div>",
    unsafe_allow_html=True,
)
