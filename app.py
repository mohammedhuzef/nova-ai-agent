import glob
import html
import json
import os
import re
import time
import streamlit as st

import pipeline

st.set_page_config(
    page_title="Nova — Autonomous AI Studio",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ============================================
# HALF-NEUMORPHIC STUDIO DESIGN SYSTEM
# ============================================
st.markdown(
    """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

    :root {
        --bg-canvas: #EAEFF6;
        --surface-card: linear-gradient(145deg, #F6F9FD 0%, #E8EEF5 100%);
        --surface-inset: #E1E7F0;
        --ink: #0F172A;
        --ink-secondary: #334155;
        --ink-muted: #475569;
        --amber: #D97706;
        --amber-bright: #F59E0B;
        --amber-soft: #FEF3C7;
        --amber-border: rgba(217, 119, 6, 0.35);
        --cobalt: #1D4ED8;
        --emerald: #059669;
        --emerald-soft: #ECFDF5;
        --rose: #E11D48;
        --rose-soft: #FFF1F2;
        --neu-shadow: -7px -7px 16px rgba(255, 255, 255, 0.9), 7px 7px 18px rgba(163, 177, 198, 0.42);
        --neu-shadow-sm: -3px -3px 8px rgba(255, 255, 255, 0.85), 4px 4px 10px rgba(163, 177, 198, 0.36);
        --neu-inset: inset 3px 3px 7px rgba(163, 177, 198, 0.46), inset -3px -3px 7px rgba(255, 255, 255, 0.85);
    }

    .stApp {
        background-color: var(--bg-canvas);
        background-image:
            radial-gradient(circle at 10% 8%, rgba(255, 255, 255, 0.82) 0%, transparent 45%),
            radial-gradient(circle at 90% 14%, rgba(254, 243, 199, 0.48) 0%, transparent 40%);
        color: var(--ink);
        font-family: 'Outfit', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    header, [data-testid="stHeader"], .stAppHeader, #MainMenu, footer {
        visibility: hidden !important;
        display: none !important;
    }

    .block-container {
        max-width: 1140px !important;
        padding-top: 1.5rem !important;
        padding-bottom: 3rem !important;
    }

    h1, h2, h3, h4 {
        font-family: 'Space Grotesk', sans-serif !important;
        color: var(--ink) !important;
        letter-spacing: -0.02em;
    }

    p, span, label, div {
        color: var(--ink);
    }

    /* Native st.container(border=True) -> Half-Neumorphic Raised Card */
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: var(--surface-card) !important;
        border: 1px solid rgba(255, 255, 255, 0.86) !important;
        border-radius: 20px !important;
        box-shadow: var(--neu-shadow) !important;
        padding: 1.4rem 1.5rem !important;
        margin-bottom: 1.15rem !important;
    }

    /* Top Studio Brand & Phase Navigation */
    .nova-topbar {
        background: var(--surface-card);
        border: 1px solid rgba(255, 255, 255, 0.88);
        box-shadow: var(--neu-shadow-sm);
        border-radius: 18px;
        padding: 0.9rem 1.25rem;
        margin-bottom: 1.5rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        flex-wrap: wrap;
    }

    .nova-brand {
        display: flex;
        align-items: center;
        gap: 12px;
    }

    .nova-logo-tile {
        width: 42px;
        height: 42px;
        border-radius: 13px;
        background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%);
        box-shadow: -2px -2px 6px rgba(255,255,255,0.8), 3px 4px 10px rgba(217, 119, 6, 0.32);
        display: flex;
        align-items: center;
        justify-content: center;
        color: #FFFFFF;
    }

    .nova-brand-name {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 1.2rem;
        font-weight: 700;
        color: var(--ink);
        line-height: 1.1;
    }

    .nova-brand-sub {
        font-size: 0.78rem;
        font-weight: 600;
        color: var(--ink-muted);
    }

    /* Recessed Neumorphic Wells */
    .nova-well {
        background-color: var(--surface-inset);
        box-shadow: var(--neu-inset);
        border: 1px solid rgba(148, 163, 184, 0.28);
        border-radius: 14px;
        padding: 0.9rem 1.1rem;
    }

    .nova-pill {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        background: var(--surface-inset);
        box-shadow: var(--neu-inset);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 9999px;
        padding: 5px 14px;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: var(--ink-secondary);
    }

    .nova-pill-amber {
        background: var(--amber-soft);
        box-shadow: none;
        border: 1px solid var(--amber-border);
        color: #92400E;
    }

    .nova-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        display: inline-block;
    }
    .nova-dot-ok {
        background: var(--emerald);
        box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.18);
    }
    .nova-dot-warn {
        background: var(--rose);
        box-shadow: 0 0 0 3px rgba(225, 29, 72, 0.18);
    }

    /* Status Cards */
    .nova-stat-card {
        background: var(--surface-card);
        border: 1px solid rgba(255, 255, 255, 0.85);
        box-shadow: var(--neu-shadow-sm);
        border-radius: 16px;
        padding: 1.05rem 1.15rem;
        height: 100%;
    }

    .nova-stat-label {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: var(--ink-muted);
        margin-bottom: 0.35rem;
    }

    .nova-stat-value {
        font-size: 1rem;
        font-weight: 700;
        color: var(--ink);
        display: flex;
        align-items: center;
        gap: 8px;
    }

    .nova-stat-meta {
        font-size: 0.8rem;
        color: var(--ink-muted);
        margin-top: 0.25rem;
    }

    /* Hero & Typography Helpers */
    .nova-hero-title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: clamp(2rem, 4vw, 2.85rem);
        font-weight: 700;
        color: var(--ink);
        line-height: 1.15;
        margin: 0.65rem 0 0.45rem;
    }

    .nova-accent {
        color: var(--amber);
    }

    .nova-subtitle {
        color: var(--ink-secondary);
        font-size: 1.03rem;
        line-height: 1.55;
        margin-bottom: 1.1rem;
    }

    .nova-thumb-frame {
        background: var(--surface-inset);
        box-shadow: var(--neu-inset);
        border-radius: 18px;
        padding: 10px;
        border: 1px solid rgba(148, 163, 184, 0.28);
    }

    .nova-thumb-frame img {
        border-radius: 12px !important;
    }

    /* Archive Prompt & Mood Styling */
    .nova-card-tag {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #92400E;
        background: var(--amber-soft);
        border: 1px solid var(--amber-border);
        border-radius: 9999px;
        padding: 3px 11px;
        display: inline-block;
        margin-bottom: 0.6rem;
    }

    .nova-field-label {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: var(--ink-muted);
        margin-bottom: 0.3rem;
    }

    .nova-prompt-text {
        font-size: 0.88rem;
        color: var(--ink-secondary);
        line-height: 1.48;
    }

    .nova-mood-badge {
        display: inline-block;
        background: #EFF6FF;
        border: 1px solid rgba(37, 99, 235, 0.25);
        color: #1E40AF;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.73rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 9999px;
        margin: 0.2rem 0.35rem 0.2rem 0;
    }

    /* Tactile Hybrid Buttons */
    .stButton > button {
        width: 100%;
        min-height: 44px;
        border-radius: 12px !important;
        font-family: 'Space Grotesk', sans-serif !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        background: var(--surface-card) !important;
        color: var(--ink) !important;
        border: 1px solid rgba(255, 255, 255, 0.88) !important;
        box-shadow: var(--neu-shadow-sm) !important;
        transition: transform 150ms ease, box-shadow 150ms ease !important;
    }

    .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: var(--neu-shadow) !important;
    }

    .stButton > button:active {
        transform: translateY(0) !important;
        box-shadow: var(--neu-inset) !important;
    }

    /* Primary CTA Buttons (Crisp Modern Half) */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%) !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(255, 255, 255, 0.3) !important;
        box-shadow: 0 6px 16px rgba(217, 119, 6, 0.28) !important;
    }

    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(135deg, #D97706 0%, #B45309 100%) !important;
        box-shadow: 0 8px 20px rgba(217, 119, 6, 0.38) !important;
        color: #FFFFFF !important;
    }

    .stButton > button[kind="primary"] p {
        color: #FFFFFF !important;
    }

    /* Live On-Air Pill */
    .nova-on-air {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: var(--rose-soft);
        border: 1px solid rgba(225, 29, 72, 0.32);
        color: #9F1239;
        padding: 6px 14px;
        border-radius: 9999px;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.8rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
    }

    /* Slider & Checkbox tweaks */
    [data-testid="stCheckbox"] label span {
        color: var(--ink) !important;
        font-weight: 600 !important;
    }
</style>
""",
    unsafe_allow_html=True,
)


# ============================================
# HELPERS & SESSION STATE
# ============================================
if "phase" not in st.session_state:
    st.session_state.phase = 1
if "num_videos" not in st.session_state:
    st.session_state.num_videos = 3
if "force_regenerate" not in st.session_state:
    st.session_state.force_regenerate = False
if "completed" not in st.session_state:
    st.session_state.completed = False


def _extract_index(path):
    match = re.search(r"output_(\d+)\.json$", path)
    return int(match.group(1)) if match else 0


def _get_archived_outputs():
    files = glob.glob("output_*.json")
    return sorted(files, key=_extract_index)


def _render_topbar():
    archived_count = len(_get_archived_outputs())
    st.markdown(
        f"""
        <div class="nova-topbar">
            <div class="nova-brand">
                <div class="nova-logo-tile" aria-hidden="true">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
                        <path d="M13 2L4 14H11L10 22L20 10H13L13 2Z" fill="currentColor"/>
                    </svg>
                </div>
                <div>
                    <div class="nova-brand-name">Nova Studio</div>
                    <div class="nova-brand-sub">Autonomous AI Video Broadcast Agent</div>
                </div>
            </div>
            <div class="nova-pill">{archived_count} Archived Broadcast{"s" if archived_count != 1 else ""}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav1, nav2, nav3 = st.columns(3)
    with nav1:
        if st.button(
            "01 · Welcome",
            key="nav_phase_1",
            type="primary" if st.session_state.phase == 1 else "secondary",
        ):
            st.session_state.phase = 1
            st.rerun()
    with nav2:
        if st.button(
            "02 · Command Center",
            key="nav_phase_2",
            type="primary" if st.session_state.phase == 2 else "secondary",
        ):
            st.session_state.phase = 2
            st.rerun()
    with nav3:
        if st.button(
            "03 · Broadcast & Archive",
            key="nav_phase_3",
            type="primary" if st.session_state.phase == 3 else "secondary",
        ):
            st.session_state.completed = True
            st.session_state.phase = 3
            st.rerun()

    st.write("")


# ============================================
# PHASE 1: WELCOME STAGE
# ============================================
def welcome_stage():
    api_status = pipeline.get_api_status()
    yt_ok = api_status["youtube_ready"]
    gem_ok = api_status["gemini_ready"]

    with st.container(border=True):
        col_text, col_art = st.columns([1.35, 1], gap="large")

        with col_text:
            st.markdown(
                '<span class="nova-pill nova-pill-amber">Autonomous Video Pipeline</span>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<h1 class="nova-hero-title">Welcome to <span class="nova-accent">Nova</span></h1>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<p class="nova-subtitle">Discover trending YouTube Shorts, analyze scene dynamics with Gemini, generate original flat-cartoon frames, and render smooth animated clips automatically.</p>',
                unsafe_allow_html=True,
            )

            s1, s2 = st.columns(2)
            with s1:
                dot = "nova-dot-ok" if yt_ok else "nova-dot-warn"
                label = "Connected" if yt_ok else "Key Missing"
                st.markdown(
                    f'<div class="nova-well"><div class="nova-stat-label">YouTube Data v3</div><div class="nova-stat-value"><span class="nova-dot {dot}"></span>{label}</div></div>',
                    unsafe_allow_html=True,
                )
            with s2:
                dot = "nova-dot-ok" if gem_ok else "nova-dot-warn"
                label = "Connected" if gem_ok else "Key Missing"
                st.markdown(
                    f'<div class="nova-well"><div class="nova-stat-label">Gemini Vision</div><div class="nova-stat-value"><span class="nova-dot {dot}"></span>{label}</div></div>',
                    unsafe_allow_html=True,
                )

            st.write("")
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Enter Command Center", type="primary", key="enter_studio"):
                    st.session_state.phase = 2
                    st.rerun()
            with b2:
                if st.button("Open Archive", key="open_archive_welcome"):
                    st.session_state.completed = True
                    st.session_state.phase = 3
                    st.rerun()

        with col_art:
            if os.path.exists("nova_thumbnail.png"):
                st.markdown('<div class="nova-thumb-frame">', unsafe_allow_html=True)
                st.image("nova_thumbnail.png", width="stretch")
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.markdown(
                    '<div class="nova-well" style="text-align:center; padding:3rem 1rem;">Nova Broadcast Deck Ready</div>',
                    unsafe_allow_html=True,
                )


# ============================================
# PHASE 2: CONFIGURATION STAGE (COMMAND CENTER)
# ============================================
def config_stage():
    api_status = pipeline.get_api_status()
    yt_ok = api_status["youtube_ready"]
    gem_ok = api_status["gemini_ready"]
    archived_count = len(_get_archived_outputs())

    st.markdown(
        '<span class="nova-pill nova-pill-amber">Command Center</span>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<h2 style="font-size:2.1rem; margin:0.4rem 0 0.25rem;">System Overview</h2>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="nova-subtitle" style="margin-bottom:1.25rem;">Verify module health and configure your next autonomous broadcast batch.</p>',
        unsafe_allow_html=True,
    )

    m1, m2, m3 = st.columns(3)
    with m1:
        dot = "nova-dot-ok" if yt_ok else "nova-dot-warn"
        txt = "Live Sync Ready" if yt_ok else "Missing YOUTUBE_API_KEY"
        st.markdown(
            f"""
            <div class="nova-stat-card">
                <div class="nova-stat-label">YouTube Discovery</div>
                <div class="nova-stat-value"><span class="nova-dot {dot}"></span>{txt}</div>
                <div class="nova-stat-meta">Fetches top-viewed Shorts (30d)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with m2:
        dot = "nova-dot-ok" if gem_ok else "nova-dot-warn"
        txt = "Engine Ready" if gem_ok else "Missing GEMINI_API_KEY"
        st.markdown(
            f"""
            <div class="nova-stat-card">
                <div class="nova-stat-label">Gemini Scene Analyzer</div>
                <div class="nova-stat-value"><span class="nova-dot {dot}"></span>{txt}</div>
                <div class="nova-stat-meta">Model: {html.escape(pipeline.DEFAULT_GEMINI_MODEL)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f"""
            <div class="nova-stat-card">
                <div class="nova-stat-label">Media Renderer</div>
                <div class="nova-stat-value"><span class="nova-dot nova-dot-ok"></span>Flux + MoviePy</div>
                <div class="nova-stat-meta">{archived_count} archive item(s) on disk</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")

    with st.container(border=True):
        st.markdown("### Broadcast Parameters")
        cc1, cc2 = st.columns([1.8, 1], gap="large")

        with cc1:
            st.markdown(
                '<div class="nova-field-label">Target Intake Volume</div>',
                unsafe_allow_html=True,
            )
            st.caption("Number of trending Shorts to fetch, analyze, illustrate, and animate.")
            num = st.slider(
                "Target Intake Volume",
                min_value=1,
                max_value=10,
                value=st.session_state.num_videos,
                label_visibility="collapsed",
            )
            st.session_state.num_videos = num

        with cc2:
            st.markdown(
                '<div class="nova-field-label">Engine Overrides</div>',
                unsafe_allow_html=True,
            )
            force = st.checkbox(
                "Force Regenerate (Ignore Cache)",
                value=st.session_state.force_regenerate,
            )
            st.session_state.force_regenerate = force
            st.caption("Re-renders JSON, image, and MP4 even if all 3 files already exist.")

    if not (yt_ok and gem_ok):
        st.warning(
            "Both `YOUTUBE_API_KEY` and `GEMINI_API_KEY` are required in `.env` before running a live broadcast."
        )

    _, col_btn, _ = st.columns([1, 1.6, 1])
    with col_btn:
        if st.button(
            "Initiate Autonomous Broadcast",
            type="primary",
            disabled=not (yt_ok and gem_ok),
            key="start_broadcast",
        ):
            st.session_state.completed = False
            st.session_state.phase = 3
            st.rerun()


# ============================================
# PHASE 3: GENERATION & RESULTS STAGE
# ============================================
def _render_archive():
    json_files = _get_archived_outputs()
    if not json_files:
        with st.container(border=True):
            st.info("No generated broadcast outputs found yet. Run a broadcast from the Command Center to create your first clip.")
            if st.button("Go to Command Center", type="primary", key="empty_to_cmd"):
                st.session_state.phase = 2
                st.rerun()
        return

    for json_path in json_files:
        index = str(_extract_index(json_path))
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as exc:
            with st.container(border=True):
                st.error(f"Could not read {json_path}: {exc}")
            continue

        image_path = f"generated_image_{index}.png"
        video_path = f"output_video_{index}.mp4"
        source_title = data.get("source_title", "")

        with st.container(border=True):
            header_html = f'<span class="nova-card-tag">Broadcast {html.escape(index)}</span>'
            if source_title:
                header_html += f' <span style="font-size:0.9rem; font-weight:600; color:#334155; margin-left:8px;">{html.escape(source_title)}</span>'
            st.markdown(header_html, unsafe_allow_html=True)

            inner_c1, inner_c2, inner_c3 = st.columns([1, 1, 1.25], gap="medium")

            with inner_c1:
                st.markdown('<div class="nova-field-label">Generated Frame</div>', unsafe_allow_html=True)
                if os.path.exists(image_path):
                    st.image(image_path, width="stretch")
                else:
                    st.markdown(
                        '<div class="nova-well">Image not rendered yet for this entry.</div>',
                        unsafe_allow_html=True,
                    )

            with inner_c2:
                st.markdown('<div class="nova-field-label">5s Motion Clip</div>', unsafe_allow_html=True)
                if os.path.exists(video_path):
                    st.video(video_path)
                else:
                    st.markdown(
                        '<div class="nova-well">Video clip not rendered yet for this entry.</div>',
                        unsafe_allow_html=True,
                    )

            with inner_c3:
                script_text = data.get("script")
                if not script_text:
                    scene_descs = [
                        s.get("description", "")
                        for s in data.get("scenes", [])
                        if isinstance(s, dict) and s.get("description")
                    ]
                    script_text = " ".join(scene_descs[:2]) if scene_descs else "N/A"
                script_html = html.escape(script_text)
                img_prompt = html.escape(data.get("image_prompt", "N/A"))
                vid_prompt = html.escape(data.get("video_prompt", "N/A"))
                st.markdown(
                    f"""
                    <div class="nova-well" style="margin-bottom:0.75rem;">
                        <div class="nova-field-label">Broadcast Script</div>
                        <div class="nova-prompt-text">{script_html}</div>
                    </div>
                    <div class="nova-well" style="margin-bottom:0.75rem;">
                        <div class="nova-field-label">Image Prompt</div>
                        <div class="nova-prompt-text">{img_prompt}</div>
                    </div>
                    <div class="nova-well">
                        <div class="nova-field-label">Video Prompt</div>
                        <div class="nova-prompt-text">{vid_prompt}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                moods = [
                    s.get("mood", "")
                    for s in data.get("scenes", [])
                    if isinstance(s, dict) and s.get("mood")
                ]
                if moods:
                    st.markdown('<div class="nova-field-label" style="margin-top:0.7rem;">Scene Moods</div>', unsafe_allow_html=True)
                    badges = "".join(
                        f'<span class="nova-mood-badge">{html.escape(str(m))}</span>'
                        for m in moods
                    )
                    st.markdown(badges, unsafe_allow_html=True)


def results_stage():
    if not st.session_state.completed:
        st.markdown(
            '<div style="text-align:center; margin-bottom:1.25rem;">'
            '<span class="nova-on-air"><span class="nova-dot nova-dot-warn"></span>On Air — Scanning &amp; Rendering</span>'
            '<h2 style="font-size:2rem; margin-top:0.65rem;">Live Autonomous Broadcast</h2>'
            "</div>",
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            with st.status("Scanning YouTube for trending Shorts...", expanded=True) as fetch_status:
                shorts = pipeline.get_trending_shorts(max_results=st.session_state.num_videos)
                if not shorts:
                    fetch_status.update(
                        label="No videos returned — check YOUTUBE_API_KEY or quota.",
                        state="error",
                    )
                    st.error("Unable to fetch trending Shorts. Return to the Command Center to check your configuration or view existing archive items.")
                    c_back, c_arch = st.columns(2)
                    with c_back:
                        if st.button("Back to Command Center", key="err_back_cmd"):
                            st.session_state.phase = 2
                            st.rerun()
                    with c_arch:
                        if st.button("View Archive Instead", type="primary", key="err_view_arch"):
                            st.session_state.completed = True
                            st.rerun()
                    return

                for v in shorts:
                    st.write(f"• {v['title']}")
                fetch_status.update(
                    label=f"Selected {len(shorts)} trending Shorts",
                    state="complete",
                )

            progress_bar = st.progress(0, text="Initializing pipeline...")
            results = []

            for i, video in enumerate(shorts, start=1):
                json_path = f"output_{i}.json"
                image_path = f"generated_image_{i}.png"
                video_path = f"output_video_{i}.mp4"
                all_cached = (
                    os.path.exists(json_path)
                    and os.path.exists(image_path)
                    and os.path.exists(video_path)
                )

                if not st.session_state.force_regenerate and all_cached:
                    progress_bar.progress(
                        i / len(shorts),
                        text=f"Signal {i}: complete archive found, skipping",
                    )
                    results.append({"json": json_path, "image": image_path, "video": video_path})
                    continue

                with st.status(f"Signal {i}: {video['title']}", expanded=True) as status:
                    def update(msg, s=status, idx=i):
                        try:
                            s.update(label=f"Signal {idx}: {msg}")
                            st.write(msg)
                        except RuntimeError:
                            pass

                    outcome = pipeline.process_video(video, i, progress_callback=update)
                    if outcome:
                        status.update(label=f"Signal {i}: broadcast ready", state="complete")
                        results.append(outcome)
                    else:
                        status.update(label=f"Signal {i}: failed", state="error")

                progress_bar.progress(i / len(shorts), text=f"{i}/{len(shorts)} processed")

            progress_bar.empty()
            st.success(f"Broadcast finished — {len(results)}/{len(shorts)} signals rendered.")
            st.session_state.completed = True
            time.sleep(0.8)
            st.rerun()
    else:
        st.markdown(
            '<span class="nova-pill nova-pill-amber">Broadcast Archive</span>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<h2 style="font-size:2rem; margin:0.4rem 0 0.25rem;">Generated Broadcasts</h2>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="nova-subtitle" style="margin-bottom:1.25rem;">Review generated cartoon frames, 5-second motion clips, and Gemini scene prompts.</p>',
            unsafe_allow_html=True,
        )

        _render_archive()

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Configure New Broadcast", type="primary", key="new_broadcast"):
                st.session_state.completed = False
                st.session_state.phase = 2
                st.rerun()
        with b2:
            if st.button("Return to Welcome", key="back_welcome"):
                st.session_state.phase = 1
                st.rerun()


# ============================================
# MAIN ROUTING
# ============================================
_render_topbar()

if st.session_state.phase == 1:
    welcome_stage()
elif st.session_state.phase == 2:
    config_stage()
else:
    results_stage()
