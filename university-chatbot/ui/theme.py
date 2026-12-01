"""Academic Luxury design system for Campus AI.

Tokens and components mirror the Stitch "Academic Luxury" spec:
Playfair Display headings, Manrope body, charcoal ink, champagne accent,
hairline borders on warm off-white surfaces.
"""

import html

import streamlit as st
from datetime import datetime

# ---------------------------------------------------------------- tokens
# Palette: 75% white/ivory, 20% charcoal/grey, 5% muted bronze.
INK = "#242424"            # deep charcoal — headings, sidebar, buttons
INK_SOFT = "#242424"
BODY = "#383838"           # soft charcoal — body copy
MUTED = "#777777"          # stone grey — secondary text
OUTLINE = "#777777"
BORDER = "#D9D6D0"         # light greige — hairlines
SURFACE = "#FFFFFF"        # white — main canvas
SURFACE_LOW = "#F3F1ED"    # warm ivory — section backgrounds
SURFACE_CONTAINER = "#F3F1ED"
SURFACE_HIGH = "#E9E5DE"
CHAMPAGNE = "#B49A75"      # muted bronze — premium accents
CHAMPAGNE_SOFT = "#EFE8DD"
ERROR = "#B33939"

# ---------------------------------------------------------------- icons
_P = {
    "dashboard": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
    "school": '<path d="M22 10 12 5 2 10l10 5 10-5Z"/><path d="M6 12v5c0 1.7 2.7 3 6 3s6-1.3 6-3v-5"/>',
    "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/>',
    "chat": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z"/>',
    "chart": '<path d="M18 20V10"/><path d="M12 20V4"/><path d="M6 20v-6"/>',
    "sliders": '<path d="M4 21v-7"/><path d="M4 10V3"/><path d="M12 21v-9"/><path d="M12 8V3"/><path d="M20 21v-5"/><path d="M20 12V3"/><path d="M1 14h6"/><path d="M9 8h6"/><path d="M17 16h6"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>',
    "plus": '<path d="M12 5v14"/><path d="M5 12h14"/>',
    "send": '<path d="M22 2 11 13"/><path d="m22 2-7 20-4-9-9-4 20-7Z"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "badge": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M15 8h4"/><path d="M15 12h4"/><path d="M7 16h10"/>',
    "trend": '<path d="m23 6-9.5 9.5-5-5L1 18"/><path d="M17 6h6v6"/>',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3"/><path d="M15 1v3"/><path d="M9 20v3"/><path d="M15 20v3"/><path d="M1 9h3"/><path d="M1 15h3"/><path d="M20 9h3"/><path d="M20 15h3"/>',
    "logout": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
    "sparkle": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3Z"/>',
    "award": '<circle cx="12" cy="8" r="6"/><path d="M8.2 13.9 7 22l5-3 5 3-1.2-8.1"/>',
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/>',
    "trash": '<path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>',
    "arrow": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "chevron": '<path d="m9 18 6-6-6-6"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/>',
}


def icon(name: str, size: int = 18, stroke: float = 1.6, color: str = "currentColor") -> str:
    path = _P.get(name, _P["sparkle"])
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true" style="flex-shrink:0">{path}</svg>'
    )


# ---------------------------------------------------------------- base css
_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400..700;1,400..700&family=Manrope:wght@300..800&display=swap');

:root {
  --surface:#FFFFFF; --surface-low:#F3F1ED; --surface-container:#F3F1ED;
  --surface-high:#E9E5DE; --border:#D9D6D0; --ink:#242424; --ink-soft:#242424;
  --body:#383838; --muted:#777777; --outline:#777777; --champagne:#B49A75;
  --champagne-soft:#EFE8DD; --bronze:#B49A75; --sidebar:#242424; --error:#B33939;
  --shadow:0 1px 2px rgba(36,36,36,.05);
}
::selection { background: var(--bronze); color:#FFFFFF; }
html, body, .stApp, .stMarkdown, p, label, input,
textarea, button, select {
  font-family: 'Manrope', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
[data-testid="stIconMaterial"] {
  font-family: 'Material Symbols Rounded' !important;
  font-weight: 400 !important; font-style: normal !important;
  letter-spacing: normal !important; text-transform: none !important;
  white-space: nowrap; direction: ltr;
  -webkit-font-feature-settings: 'liga'; -webkit-font-smoothing: antialiased;
}
.stApp { background: var(--surface); color: var(--body); }
.stApp::before {
  content: ""; position: fixed; inset: -48px; z-index: 0; pointer-events: none;
  background: url("/app/static/campus-bg.jpg") center / cover no-repeat;
  filter: blur(12px) saturate(.9); opacity: .14; transform: translateZ(0);
}
[data-testid="stAppViewContainer"], [data-testid="stMain"] { background: transparent !important; }
.block-container { position: relative; z-index: 1; }

header[data-testid="stHeader"] { background:transparent !important; }
[data-testid="stToolbar"], #MainMenu, footer, [data-testid="stDecoration"],
[data-testid="stStatusWidget"] { display:none !important; }
[data-testid="stExpandSidebarButton"] button {
  background:#fff !important; border:1px solid var(--border) !important;
  border-radius:10px !important; color:var(--ink) !important;
  box-shadow:var(--shadow);
}
[data-testid="stSidebarNav"], [data-testid="stSidebarNavItems"],
[data-testid="stSidebarNavSeparator"] { display:none !important; }

.block-container { padding: 1.5rem 2rem 2.5rem; max-width: 1240px; }

h1,h2,h3,h4,h5 { font-family:'Playfair Display', Georgia, serif !important;
  color: var(--ink); font-weight:500 !important; letter-spacing:-0.015em; }
h1 em, h2 em, h3 em, .rb-hero em { color: var(--bronze); font-style: italic;
  background: linear-gradient(180deg, transparent 64%, rgba(180,154,117,.22) 64%);
  padding: 0 3px; }
h1 { font-size:2.6rem; line-height:1.12; }
h2 { font-size:1.9rem; line-height:1.2; }
h3 { font-size:1.35rem; }
p, li, .stMarkdown, [data-testid="stMarkdownContainer"] { color: var(--body); }
strong, b { color: var(--ink); }
mark { background: linear-gradient(transparent 58%, rgba(180,154,117,.32) 58%);
  color: var(--ink); padding: 0 2px; }
a { color: var(--ink); text-decoration:none; }
hr { border:none; border-top:1px solid var(--border); margin:1.5rem 0; }

/* ---------- sidebar (deep charcoal, chat history) ---------- */
section[data-testid="stSidebar"] {
  background: var(--sidebar); border-right:none;
}
/* Only pin the width while open; a forced width breaks Streamlit's collapse
   animation and leaves an empty 320px column on pages without a sidebar. */
section[data-testid="stSidebar"][aria-expanded="true"] {
  width: 320px !important; min-width: 320px !important;
}
[data-testid="stSidebar"] * { color:#E7E2D9; }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3, [data-testid="stSidebar"] h4 { color:#FFFFFF !important; }
[data-testid="stSidebarContent"] { padding: 1rem 0.9rem 0.5rem; }
[data-testid="stSidebarUserContent"] { padding: 0 !important; }
[data-testid="stSidebarCollapseButton"] button { color:#CFCAC1; }
[data-testid="stSidebar"] .rb-brand .name { color:#FFFFFF; }
[data-testid="stSidebar"] .rb-brand .tag { color:var(--bronze); }
[data-testid="stSidebar"] .rb-brand .mark { background:rgba(180,154,117,.18); color:var(--bronze); }
[data-testid="stSidebar"] .rb-eyebrow { color:var(--bronze); }
[data-testid="stSidebar"] .rb-recent .t { color:#F5F2EC; }
[data-testid="stSidebar"] .rb-recent .m { color:#A9A39A; }
[data-testid="stSidebar"] .rb-recent:hover { background:rgba(255,255,255,.07); border-color:transparent; }
[data-testid="stSidebar"] .rb-pill {
  background:rgba(255,255,255,.06); border-color:#3A3A3A; color:#E7E2D9;
}
[data-testid="stSidebar"] .rb-pill .dot { background:var(--bronze); }
[data-testid="stSidebar"] .stButton > button {
  background:rgba(255,255,255,.06); border-color:#3A3A3A; color:#F5F2EC;
}
[data-testid="stSidebar"] .stButton > button:hover {
  background:var(--bronze); border-color:var(--bronze); color:#FFFFFF;
}
[data-testid="stSidebar"] hr { border-top:1px solid #3A3A3A; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] .stCaption { color:#A9A39A !important; }
[data-testid="stSidebar"] .stTextInput input {
  background:rgba(255,255,255,.06) !important; border-color:#3A3A3A !important;
  color:#F5F2EC !important;
}
[data-testid="stSidebar"] .stTextInput input::placeholder { color:#A9A39A !important; }
[data-testid="stSidebar"] .stTextInput label { color:#A9A39A !important; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { color:#CFCAC1; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { color:#FFFFFF; background:rgba(255,255,255,.06); }

/* ---------- buttons ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button,
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"] {
  font-family:'Manrope', sans-serif; font-weight:600; font-size:13px;
  border-radius:10px; border:1px solid var(--border); background:#fff;
  color:var(--ink); padding:.55rem 1rem; transition:all .18s ease; box-shadow:none;
}
.stButton > button:hover, .stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {
  border-color: var(--bronze); background: var(--champagne-soft); color: var(--ink);
}
.stButton > button *, .stDownloadButton > button *,
.stFormSubmitButton > button * { color: inherit !important; }
.st-key-login_card .stFormSubmitButton, .st-key-login_card .stFormSubmitButton > button {
  width: 100%;
}
[data-testid="stBaseButton-primary"], .stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primaryFormSubmit"] {
  background: var(--ink-soft); color:#fff; border-color: var(--ink-soft);
}
[data-testid="stBaseButton-primary"]:hover, .stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primaryFormSubmit"]:hover {
  background: var(--bronze); border-color: var(--bronze); color: var(--ink);
}

/* ---------- inputs ---------- */
.stTextInput input, .stNumberInput input, .stTextArea textarea, .stDateInput input {
  background: var(--surface-low) !important; border:1px solid var(--border) !important;
  border-radius:10px !important; color: var(--ink) !important;
  font-size:14px !important; padding:.6rem .8rem !important;
}
.stTextInput input:focus, .stTextArea textarea:focus, .stNumberInput input:focus {
  border-color: var(--bronze) !important; box-shadow:0 0 0 3px rgba(180,154,117,.16) !important;
}
.stTextInput label, .stTextArea label, .stSelectbox label, .stNumberInput label,
.stDateInput label, .stSlider label, .stFileUploader label, .stRadio label {
  font-size:11px !important; text-transform:uppercase; letter-spacing:.07em;
  color: var(--muted) !important; font-weight:700 !important;
}
[data-baseweb="select"] > div {
  background: var(--surface-low); border-color: var(--border);
  border-radius:10px; font-size:14px;
}

/* ---------- chat ---------- */
[data-testid="stChatMessage"] {
  background: transparent; padding:0; gap:.7rem; margin-bottom:1.1rem;
  align-items:flex-start;
}
[data-testid="stChatMessage"] > div:last-child {
  padding: 0.95rem 1.25rem; font-size:14.5px; line-height:1.65;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  flex-direction: row-reverse;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) > div:last-child {
  background: var(--ink-soft); color:#fff; border-radius:16px 16px 4px 16px;
  max-width: 78%; margin-left:auto;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) > div:last-child * {
  color:#fff;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) > div:last-child {
  background: var(--surface-low); border:1px solid var(--border);
  border-radius:16px 16px 16px 4px; max-width: 85%;
}
[data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"] {
  background: var(--surface-container) !important; border:1px solid var(--border);
  border-radius:50%; width:34px; height:34px; min-width:34px;
  display:flex; align-items:center; justify-content:center; font-size:15px;
}
[data-testid="stChatMessageAvatarAssistant"] { background: var(--champagne) !important; }

[data-testid="stChatInput"] {
  background: var(--surface-low); border:1px solid var(--border);
  border-radius:16px; box-shadow: var(--shadow); padding:4px;
}
[data-testid="stChatInput"] textarea { background: transparent !important; font-size:14.5px !important; }
[data-testid="stChatInput"] textarea:focus { box-shadow:none !important; }
[data-testid="stChatInput"] button { background: var(--ink-soft); color:#fff; border-radius:10px; }
[data-testid="stChatInput"] button:hover { background: var(--champagne); color: var(--ink); }
[data-testid="stBottom"] { background: linear-gradient(to top, rgba(255,255,255,.95) 72%, rgba(255,255,255,0)); }
[data-testid="stBottom"] > div { max-width: 860px; margin:0 auto; padding-bottom:10px; }

/* ---------- generic containers ---------- */
[data-testid="stExpander"] {
  border:1px solid var(--border); border-radius:12px; background:#fff; overflow:hidden;
}
[data-testid="stExpander"] summary { font-size:13px; font-weight:600; color:var(--ink); }
[data-testid="stAlert"] { border-radius:12px; border:1px solid var(--border); font-size:13.5px; }
[data-testid="stDataFrame"] { border:1px solid var(--border); border-radius:12px; }
[data-testid="stMetric"] {
  background: var(--surface-low); border:1px solid var(--border);
  border-radius:12px; padding:1rem 1.1rem;
}
[data-testid="stMetricLabel"] p { font-size:11px !important; text-transform:uppercase;
  letter-spacing:.07em; color:var(--muted) !important; font-weight:700; }
[data-testid="stMetricValue"] { font-family:'Playfair Display', serif; color:var(--ink); }
.stProgress > div > div > div { background: var(--champagne); }
.stTabs [data-baseweb="tab-list"] { gap:1.4rem; border-bottom:1px solid var(--border); }
.stTabs [data-baseweb="tab"] { font-size:13px; font-weight:600; color:var(--muted); padding-bottom:.6rem; }
.stTabs [aria-selected="true"] { color: var(--ink) !important; }
.stTabs [data-baseweb="tab-highlight"] { background: var(--ink); }
[data-testid="stPageLink"] a { font-size:13px; font-weight:600; color:var(--muted); padding:6px 8px; }
[data-testid="stPageLink"] a:hover { color: var(--ink); }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { font-size:14px; padding:8px 10px; border-radius:8px; }

/* ---------- custom components ---------- */
.rb-topbar { display:flex; align-items:center; justify-content:space-between;
  gap:18px; flex-wrap:wrap; margin-bottom:8px; }
.rb-topbar .rb-brand { padding-bottom:2px; }
.rb-brand { display:flex; align-items:center; gap:10px; padding:2px 4px 10px; }
.rb-brand .mark {
  width:34px; height:34px; border-radius:9px; background:var(--ink-soft); color:var(--champagne);
  display:flex; align-items:center; justify-content:center;
}
.rb-brand .name { font-family:'Playfair Display', serif; font-size:21px; letter-spacing:-.02em; color:var(--ink); line-height:1; }
.rb-brand .tag { font-size:9px; letter-spacing:.16em; text-transform:uppercase; color:var(--outline); margin-top:3px; }

.rb-eyebrow { font-size:10.5px; letter-spacing:.16em; text-transform:uppercase; color:var(--bronze); font-weight:700; }
.rb-pill {
  display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:999px;
  background:var(--surface-container); border:1px solid var(--border);
  font-size:10.5px; font-weight:700; letter-spacing:.05em; color:var(--ink);
}
.rb-pill .dot { width:6px; height:6px; border-radius:50%; background:var(--champagne); }
.rb-pill.warn { background:#FBF3E6; border-color:#EBD9BC; color:#7A5A22; }
.rb-pill.bad { background:#FBEDED; border-color:#EBCFCF; color:var(--error); }

.rb-card { background:#fff; border:1px solid var(--border); border-radius:14px; padding:22px; }
.rb-card-low { background:var(--surface-low); border:1px solid var(--border); border-radius:14px; padding:22px; }
.rb-card h3 { margin:0 0 4px; }

.rb-kpi {
  background:var(--surface-low); border:1px solid var(--border); border-radius:14px;
  padding:18px 20px; height:100%;
}
.rb-kpi .top { display:flex; align-items:flex-start; justify-content:space-between; gap:10px; margin-bottom:14px; }
.rb-kpi .label { font-size:10px; letter-spacing:.11em; text-transform:uppercase; color:var(--muted); font-weight:700; line-height:1.4; }
.rb-kpi .ico { width:32px; height:32px; border-radius:9px; background:#fff; border:1px solid var(--border);
  display:flex; align-items:center; justify-content:center; color:var(--ink); }
.rb-kpi .value { font-family:'Playfair Display', serif; font-size:29px; line-height:1; color:var(--ink); }
.rb-kpi .delta { display:flex; align-items:center; gap:5px; margin-top:9px; font-size:11px; color:var(--muted); font-weight:600; }

.rb-row { display:flex; align-items:center; justify-content:space-between; gap:12px;
  padding:12px 0; border-bottom:1px solid var(--border); }
.rb-row:last-child { border-bottom:none; }
.rb-row .lead { display:flex; align-items:center; gap:12px; min-width:0; }
.rb-row .title { font-size:13.5px; font-weight:600; color:var(--ink); }
.rb-row .sub { font-size:11.5px; color:var(--muted); }

.rb-welcome {
  display:flex; gap:18px; align-items:center; background:var(--surface-low);
  border:1px solid var(--border); border-radius:18px; padding:24px 26px; margin-bottom:18px;
}
.rb-welcome .halo { width:56px; height:56px; border-radius:15px; background:var(--ink-soft);
  color:var(--champagne); display:flex; align-items:center; justify-content:center; flex-shrink:0; }
.rb-welcome h2 { margin:0 0 6px; font-size:1.55rem; position:relative; padding-left:12px; }
.rb-welcome h2::before { content:""; position:absolute; left:0; top:.14em; bottom:.14em;
  width:3px; border-radius:2px; background:var(--bronze); }
.rb-welcome p { margin:0; color:var(--body); font-size:13.5px; line-height:1.6; max-width:60ch; }

.rb-hero { padding:54px 0 44px; }
.rb-hero h1 { font-size:3.2rem; margin:0 0 16px; }
.rb-hero p { color:var(--body); font-size:16px; line-height:1.7; max-width:56ch; }
.rb-stat { border-top:1px solid var(--border); padding-top:14px; }
.rb-stat .v { font-family:'Playfair Display', serif; font-size:27px; }
.rb-stat .l { font-size:10.5px; letter-spacing:.1em; text-transform:uppercase; color:var(--outline); font-weight:700; margin-top:2px; }

.rb-course { background:#fff; border:1px solid var(--border); border-radius:14px; padding:22px; height:100%; }
.rb-course .kind { font-size:10px; letter-spacing:.12em; text-transform:uppercase; color:var(--outline); font-weight:700; }
.rb-course h3 { margin:8px 0 6px; font-size:1.2rem; }
.rb-course p { font-size:12.5px; color:var(--body); line-height:1.6; margin:0; }
.rb-course .meta { display:flex; justify-content:space-between; margin-top:16px; padding-top:12px;
  border-top:1px solid var(--border); font-size:11.5px; color:var(--muted); font-weight:600; }

.rb-recent { display:block; padding:10px 11px; border-radius:10px; border:1px solid transparent;
  margin-bottom:2px; }
.rb-recent:hover { background:#fff; border-color:var(--border); }
.rb-recent .t { font-size:12.5px; font-weight:600; color:var(--ink); white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }
.rb-recent .m { display:flex; justify-content:space-between; font-size:10.5px; color:var(--outline);
  margin-top:3px; }

.rb-sec-title { display:flex; align-items:baseline; justify-content:space-between; gap:14px; margin:2px 0 12px; }
.rb-sec-title h2, .rb-sec-title h3 { margin:0; }
.rb-sec-title h2 { position:relative; padding-left:14px; }
.rb-sec-title h2::before { content:""; position:absolute; left:0; top:.14em; bottom:.14em;
  width:3px; border-radius:2px; background:var(--bronze); }
.rb-sec-title .sub { font-size:12px; color:var(--muted); }
.rb-divider { height:1px; background:var(--border); margin:26px 0; }

.rb-auth-wrap { max-width:520px; margin:6vh auto 0; }
.rb-auth-card { background:#fff; border:1px solid var(--border); border-radius:16px;
  padding:34px 34px 26px; box-shadow:0 18px 50px -28px rgba(26,26,26,.28); }
.rb-auth-card h1 { font-size:2rem; margin:14px 0 8px; }
.rb-auth-card .lede { color:var(--body); font-size:13.5px; line-height:1.65; margin:0 0 22px; }
.rb-auth-foot { text-align:center; font-size:11px; color:var(--outline); margin-top:18px; line-height:1.7; }

/* ---------- explicit navigation (st.page_link cannot target the main page) */
.rb-nav { display:flex; align-items:center; gap:4px; flex-wrap:wrap; }
.rb-nav-link {
  display:inline-flex; align-items:center; gap:6px; padding:7px 11px;
  border-radius:9px; border:1px solid transparent; font-size:12.5px;
  font-weight:600; color:var(--muted); line-height:1.2; white-space:nowrap;
  transition:background .16s ease, color .16s ease, border-color .16s ease;
}
.rb-nav-link:hover { color:var(--ink); background:var(--surface-low); border-color:var(--border); }
.rb-nav-link.active { color:var(--ink); background:var(--surface-low); border-color:var(--border); }
[data-testid="stSidebar"] .rb-nav { gap:2px; }
[data-testid="stSidebar"] .rb-nav-link { color:#CFCAC1; padding:8px 10px; }
[data-testid="stSidebar"] .rb-nav-link:hover,
[data-testid="stSidebar"] .rb-nav-link.active {
  color:#FFFFFF; background:rgba(255,255,255,.07); border-color:transparent;
}

:where(button, a, input, textarea, select):focus-visible {
  outline:2px solid var(--bronze); outline-offset:2px;
}

@media (max-width: 900px) {
  .block-container { padding: 1.25rem 1rem 2rem; }
  .rb-hero { padding: 30px 0 26px; }
  .rb-hero h1 { font-size: 2.25rem; }
  .rb-welcome { flex-direction: column; align-items: flex-start; }
  .rb-sec-title { flex-direction: column; align-items: flex-start; gap: 4px; }
}

"""

# Admin-only overrides: deep charcoal navigation rail, white content canvas.
_ADMIN_CSS = """
section[data-testid="stSidebar"] {
  background:var(--ink) !important; border-right:none !important;
}
section[data-testid="stSidebar"][aria-expanded="true"] {
  width:268px !important; min-width:268px !important;
}
[data-testid="stSidebar"] * { color:#E7E2D9; }
[data-testid="stSidebar"] .rb-brand .name { color:#FFFFFF; }
[data-testid="stSidebar"] .rb-brand .tag { color:var(--champagne); }
[data-testid="stSidebar"] .rb-brand .mark {
  background:rgba(180,154,117,.18); color:var(--champagne);
}
[data-testid="stSidebar"] [role="radiogroup"] { gap:2px; }
[data-testid="stSidebar"] [role="radiogroup"] label {
  padding:6px 12px; border-radius:9px; width:100%; transition:all .16s ease;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background:rgba(255,255,255,.06); }
[data-testid="stSidebar"] [role="radiogroup"] label p {
  font-size:13.5px !important; font-weight:500 !important; text-transform:none !important;
  letter-spacing:0 !important; color:#D8D3CA !important;
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
  background:rgba(180,154,117,.16);
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {
  color:#FFFFFF !important; font-weight:600 !important;
}
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display:none; }
[data-testid="stSidebar"] hr { border-top:1px solid #3A3A3A; }
[data-testid="stSidebar"] .stButton > button {
  background:rgba(255,255,255,.06); border-color:#3A3A3A; color:#FFFFFF;
  font-size:10.5px; padding:.35rem .2rem; white-space:nowrap;
}
[data-testid="stSidebar"] .stButton > button:hover {
  background:var(--champagne); border-color:var(--champagne); color:var(--ink);
}
"""


def apply_theme(admin: bool = False) -> None:
    """Inject the Academic Luxury stylesheet."""
    css = _CSS + (_ADMIN_CSS if admin else "")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


# ---------------------------------------------------------------- helpers
def rel_time(dt) -> str:
    if not dt:
        return ""
    try:
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        delta = datetime.now() - dt
        secs = delta.total_seconds()
        if secs < 90:
            return "just now"
        if secs < 3600:
            return f"{int(secs // 60)}m ago"
        if secs < 86400:
            return f"{int(secs // 3600)}h ago"
        if secs < 172800:
            return "yesterday"
        if secs < 604800:
            return f"{int(secs // 86400)}d ago"
        return dt.strftime("%d %b")
    except Exception:
        return ""


def brand(compact: bool = False) -> str:
    mark = icon("school", 18)
    return f"""
    <div class="rb-brand">
      <div class="mark">{mark}</div>
      <div>
        <div class="name">Campus</div>
        <div class="tag">AI Assistant</div>
      </div>
    </div>
    """


def pill(text: str, tone: str = "") -> str:
    safe_tone = html.escape(str(tone), quote=True)
    return (
        f'<span class="rb-pill {safe_tone}"><span class="dot"></span>'
        f"{html.escape(str(text))}</span>"
    )


def kpi(label: str, value, icon_name: str, delta: str = "") -> str:
    d = ""
    if delta:
        d = (
            f'<div class="delta">{icon("trend", 13)}'
            f"<span>{html.escape(str(delta))}</span></div>"
        )
    return f"""
    <div class="rb-kpi">
      <div class="top">
        <span class="label">{html.escape(str(label))}</span>
        <span class="ico">{icon(icon_name, 16)}</span>
      </div>
      <div class="value">{html.escape(str(value))}</div>
      {d}
    </div>
    """


def nav_link(href: str, label: str, active: bool = False, icon_name: str = "") -> str:
    """Internal navigation link.

    ``st.page_link`` cannot resolve the main script in some Streamlit builds
    (it raises ``KeyError: url_pathname``), so internal links use plain anchors.
    """
    classes = "rb-nav-link active" if active else "rb-nav-link"
    glyph = icon(icon_name, 15) if icon_name else ""
    return (
        f'<a class="{classes}" href="{html.escape(href, quote=True)}" target="_self">'
        f"{glyph}<span>{html.escape(label)}</span></a>"
    )


def nav(*links: str, align: str = "left") -> str:
    """Wrap pre-built ``nav_link`` fragments in a flex container."""
    return f'<div class="rb-nav" style="justify-content:{align}">{"".join(links)}</div>'


def section_title(title: str, subtitle: str = "", tag: str = "h2") -> str:
    sub = f'<span class="sub">{subtitle}</span>' if subtitle else ""
    return f'<div class="rb-sec-title"><{tag}>{title}</{tag}>{sub}</div>'


def row(title: str, sub: str = "", right: str = "", icon_name: str = "") -> str:
    lead_icon = f'<span style="color:var(--outline)">{icon(icon_name, 17)}</span>' if icon_name else ""
    sub_html = f'<div class="sub">{sub}</div>' if sub else ""
    return f"""
    <div class="rb-row">
      <div class="lead">{lead_icon}<div style="min-width:0">
        <div class="title">{title}</div>{sub_html}
      </div></div>
      <div style="font-size:12px;color:var(--muted);font-weight:600;white-space:nowrap">{right}</div>
    </div>
    """
