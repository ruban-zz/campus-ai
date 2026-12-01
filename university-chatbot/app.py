"""Campus AI — admissions chat assistant."""

from __future__ import annotations

import html
import json

import streamlit as st

from core.llm import LLMError, build_messages, chat_stream, resolve_backend
from database import (
    get_chat_history,
    get_course_data,
    get_faq,
    get_model_config,
    get_or_create_user_session,
    init_database,
    save_chat,
    save_feedback,
)
from ui.theme import apply_theme, brand, icon, nav, nav_link, pill, rel_time

st.set_page_config(
    page_title="Campus AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
init_database()

user_id = get_or_create_user_session()

st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending", None)

DEFAULT_SYSTEM_PROMPT = "You are a helpful university admission counselor chatbot."


@st.cache_data(ttl=60, show_spinner=False)
def _backend():
    return resolve_backend()


backend = _backend()
config = get_model_config()
courses = get_course_data()
faq_injection = bool(config.get("faq_injection", True))
faqs = get_faq(12) if faq_injection else []


def system_prompt(question: str) -> str:
    """Keep the context tiny so a 1.7B model stays on topic."""
    q = question.lower()
    keys = [k for k in courses if k.lower() in q]
    subset = {k: courses[k] for k in keys} if keys else courses

    compact = {}
    wanted = ("duration", "fees", "fee", "eligibility", "subjects", "seats", "description")
    for name, info in list(subset.items())[:6]:
        if isinstance(info, dict):
            trimmed = {k: v for k, v in info.items() if k.lower() in wanted}
            compact[name] = trimmed or info
        else:
            compact[name] = info

    faq_text = "\n".join(
        f"- {f.get('question')}: {f.get('answer')}" for f in (faqs or [])[:5]
    )

    prompt = f"""You are Campus AI, a warm and precise admissions counsellor for Campus University.

Rules:
- Answer only from the reference data below.
- If a detail is missing, say so plainly and point the student to admissions@campus.edu.
- Keep replies under 120 words, use short paragraphs, and avoid headings.
- Never invent fees, dates, or eligibility rules.

PROGRAMS: {json.dumps(compact)[:2200]}

FAQS: {faq_text[:900]}"""

    custom = str(config.get("system_prompt") or "").strip()
    if custom and custom != DEFAULT_SYSTEM_PROMPT:
        prompt += f"\n\nADMIN GUIDANCE: {custom[:600]}"
    return prompt


def _examples() -> list[str]:
    raw = config.get("example_questions") or []
    if isinstance(raw, str):
        raw = [line.strip() for line in raw.splitlines() if line.strip()]
    return [str(item).strip() for item in raw if str(item).strip()][:4]


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown(brand(), unsafe_allow_html=True)

    if st.button("New chat", icon=":material/add:", type="primary", width="stretch"):
        st.session_state.messages = []
        st.rerun()

    search = st.text_input(
        "Search conversations",
        placeholder="Search conversations",
        label_visibility="collapsed",
    )

    history = get_chat_history(
        user_id=user_id,
        limit=30,
        projection={
            "_id": 0,
            "user_message": 1,
            "bot_response": 1,
            "timestamp": 1,
        },
    ) or []
    seen, recents = set(), []
    for doc in history:
        question = (doc.get("user_message") or "").strip()
        if not question or question.lower() in seen:
            continue
        seen.add(question.lower())
        recents.append(doc)

    if search:
        needle = search.lower()
        recents = [d for d in recents if needle in (d.get("user_message") or "").lower()]
    recents = recents[:7]

    st.markdown(
        '<div class="rb-eyebrow" style="margin:16px 0 6px">Recent</div>',
        unsafe_allow_html=True,
    )
    if recents:
        for i, doc in enumerate(recents):
            question = (doc.get("user_message") or "").strip()
            label = question[:44] + ("…" if len(question) > 44 else "")
            if st.button(
                label,
                key=f"recent_{i}",
                width="stretch",
                help=rel_time(doc.get("timestamp")),
            ):
                st.session_state.messages = [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": doc.get("bot_response", "")},
                ]
                st.rerun()
    else:
        st.caption("No conversations yet.")

    st.markdown(
        '<div class="rb-eyebrow" style="margin:18px 0 6px">Try asking</div>',
        unsafe_allow_html=True,
    )
    for i, suggestion in enumerate(_examples()):
        if st.button(suggestion, key=f"sug_{i}", width="stretch"):
            st.session_state.pending = suggestion
            st.rerun()

    tone = "" if backend.available else "bad"
    st.markdown(
        f'<div class="rb-card-low" style="padding:12px 14px;margin-top:16px">'
        f'{pill(backend.label + " · " + backend.model, tone)}'
        f'<div style="font-size:11px;color:var(--muted);margin-top:8px">{html.escape(backend.detail)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        nav(
            nav_link("/", "Chat", active=True, icon_name="chat"),
            nav_link("/Home", "Home", icon_name="school"),
            nav_link("/admin", "Admin", icon_name="lock"),
            align="flex-start",
        ),
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ header
state_pill = pill(
    "Online" if backend.available else "Offline",
    "" if backend.available else "bad",
)
header_nav = nav(
    nav_link("/Home", "Home", icon_name="school"),
    nav_link("/admin", "Admin portal", icon_name="lock"),
    align="flex-end",
)
st.markdown(
    f'<div class="rb-topbar">'
    f'<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">'
    f'<h1 style="font-size:1.85rem;margin:0">Campus AI Assistant</h1>'
    f"{state_pill}</div>{header_nav}</div>",
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ conversation
chat_warning = st.session_state.pop("chat_warning", None)
if chat_warning:
    st.warning(chat_warning)

if not st.session_state.messages:
    welcome = str(
        config.get("welcome_message")
        or "Hello! I'm Campus University's admissions assistant."
    ).strip()
    welcome_html = html.escape(welcome).replace("\n", "<br>")
    st.markdown(
        f'<div class="rb-welcome">'
        f'<div class="halo">{icon("sparkle", 26)}</div>'
        f"<div><h2>Good to see you.</h2>"
        f"<p>{welcome_html}</p></div></div>",
        unsafe_allow_html=True,
    )

for idx, message in enumerate(st.session_state.messages):
    avatar = "🧑" if message["role"] == "user" else "🎓"
    with st.chat_message(message["role"], avatar=avatar):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            up, down, _ = st.columns([1, 1, 6])
            if up.button("Helpful", key=f"up_{idx}", width="stretch"):
                save_feedback(user_id, "positive")
                st.toast("Thanks — noted.")
            if down.button("Not quite", key=f"down_{idx}", width="stretch"):
                save_feedback(user_id, "negative")
                st.toast("Thanks — we'll improve this.")


typed = st.chat_input("Ask about courses, fees, eligibility, or admissions…")
pending = st.session_state.pop("pending", None)
prompt = typed or pending

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    payload = build_messages(
        system_prompt(prompt),
        st.session_state.messages[:-1],
        prompt,
    )

    try:
        temperature = float(config.get("temperature", 0.4))
    except (TypeError, ValueError):
        temperature = 0.4
    try:
        max_tokens = int(config.get("max_tokens", 1000))
    except (TypeError, ValueError):
        max_tokens = 1000

    final = None
    with st.chat_message("assistant", avatar="🎓"):
        placeholder = st.empty()
        placeholder.markdown(
            '<span style="color:#666;font-size:13px">Consulting the catalogue…</span>',
            unsafe_allow_html=True,
        )
        acc = ""
        try:
            for chunk in chat_stream(
                payload,
                backend=backend,
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                acc += chunk
                placeholder.markdown(acc + "▌")
            final = acc.strip()
            if not final:
                raise LLMError("The model returned an empty reply.")
            placeholder.markdown(final)
        except LLMError as exc:
            placeholder.empty()
            st.error(exc.message)
            if exc.hint:
                st.info(exc.hint)
        except Exception as exc:  # noqa: BLE001
            placeholder.empty()
            st.error(f"Something went wrong: {exc}")

    if final:
        st.session_state.messages.append({"role": "assistant", "content": final})
        if not save_chat(prompt, final, user_id=user_id):
            st.session_state["chat_warning"] = (
                "The reply was generated, but it could not be saved."
            )
        st.rerun()
    else:
        st.session_state.messages.pop()
