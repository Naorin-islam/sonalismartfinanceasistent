"""Visual layer: brand tokens and one injected stylesheet.

Streamlit's DOM changes between versions, so every selector here is a
progressive enhancement: if a selector stops matching, the app still works and
only loses a decorative detail. The custom ``.sb-*`` classes are ours and stable.
"""

from __future__ import annotations

import streamlit as st

GREEN = "#0B5D3B"
GREEN_DARK = "#063A25"
GOLD = "#C9A227"
INK = "#12261B"

_CSS = f"""
<style>
/* ------------------------------ tokens ------------------------------- */
:root {{
    --sb-green: {GREEN};
    --sb-green-dark: {GREEN_DARK};
    --sb-gold: {GOLD};
    --sb-ink: {INK};
    --sb-muted: #5B6B60;
    --sb-line: #E1E7DE;
    --sb-paper: #FFFFFF;
    --sb-wash: #F5F7F3;
}}

/* ------------------------------ shell -------------------------------- */
[data-testid="stAppViewContainer"] {{
    background:
        radial-gradient(1100px 480px at 78% -12%, rgba(201,162,39,.10), transparent 62%),
        radial-gradient(900px 420px at 4% 0%, rgba(11,93,59,.08), transparent 58%),
        var(--sb-wash);
}}
[data-testid="stHeader"] {{ background: transparent; }}
#MainMenu, footer {{ visibility: hidden; }}
.block-container {{ padding-top: 1.2rem; padding-bottom: 6.5rem; max-width: 940px; }}

/* ------------------------------ hero --------------------------------- */
.sb-hero {{
    position: relative;
    border-radius: 16px;
    padding: 13px 20px 12px;
    background:
        radial-gradient(700px 220px at 92% -40%, rgba(201,162,39,.28), transparent 70%),
        linear-gradient(135deg, var(--sb-green-dark) 0%, var(--sb-green) 62%, #0E6B45 100%);
    color: #F3F8F4;
    box-shadow: 0 10px 26px rgba(6,58,37,.18);
    margin-bottom: 10px;
    overflow: hidden;
}}
.sb-hero::after {{
    content: "";
    position: absolute; left: 0; right: 0; bottom: 0; height: 3px;
    background: linear-gradient(90deg, var(--sb-gold), rgba(201,162,39,.15));
}}
.sb-hero .sb-eyebrow {{
    font-size: .64rem; letter-spacing: .18em; text-transform: uppercase;
    color: rgba(243,248,244,.72); margin-bottom: 2px;
}}
.sb-hero h1 {{
    font-size: 1.34rem; line-height: 1.15; margin: 0 0 3px 0;
    font-weight: 700; letter-spacing: -.01em;
}}
.sb-hero p {{ margin: 0; font-size: .8rem; color: rgba(243,248,244,.86); max-width: 66ch; }}
.sb-hero .sb-chips {{ margin-top: 7px; display: flex; flex-wrap: wrap; gap: 6px; }}
.sb-chip {{
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.22);
    font-size: .67rem; letter-spacing: .02em; color: #EDF6EF;
}}

/* ------------------------------ sidebar ------------------------------ */
[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #06301F 0%, #0A4A31 48%, #07402A 100%);
    border-right: 1px solid rgba(255,255,255,.06);
}}
[data-testid="stSidebar"] .block-container {{ padding-top: 1.4rem; }}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] li,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {{
    color: #E8F1EA;
}}
[data-testid="stSidebar"] [data-testid="stButton"] button,
[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"] button {{
    background: rgba(255,255,255,.07);
    color: #F1F7F2;
    border: 1px solid rgba(255,255,255,.16);
    border-radius: 10px;
    text-align: left;
    justify-content: flex-start;
    font-size: .82rem;
    line-height: 1.35;
    padding: .5rem .7rem;
    transition: background .15s ease, border-color .15s ease, transform .15s ease;
}}
[data-testid="stSidebar"] [data-testid="stButton"] button p,
[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"] button p {{
    color: #F1F7F2;
    font-size: .82rem;
    line-height: 1.35;
}}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover,
[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"] button:hover {{
    background: rgba(255,255,255,.15);
    border-color: var(--sb-gold);
    color: #FFFFFF;
}}
[data-testid="stSidebar"] [data-testid="stButton"] button:focus:not(:active),
[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"] button:focus:not(:active) {{
    border-color: var(--sb-gold);
    color: #FFFFFF;
}}
[data-testid="stSidebar"] [data-testid="stExpander"] {{
    border: 1px solid rgba(255,255,255,.14);
    border-radius: 12px;
    background: rgba(255,255,255,.04);
}}
[data-testid="stSidebar"] [data-testid="stExpander"] summary {{
    color: #E8F1EA; font-size: .84rem;
}}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,.12); }}

/* ------------------------------ chat -------------------------------- */
[data-testid="stChatMessage"] {{
    background: var(--sb-paper);
    border: 1px solid var(--sb-line);
    border-radius: 16px;
    padding: 14px 18px;
    box-shadow: 0 1px 2px rgba(6,58,37,.05);
    margin-bottom: .55rem;
}}
[data-testid="stChatMessage"]:hover {{ border-color: #D2DED0; }}
[data-testid="stChatMessage"] p {{ color: var(--sb-ink); }}
[data-testid="stChatMessage"] li {{ color: var(--sb-ink); }}

/* Composer */
[data-testid="stChatInput"] {{
    background: #FFFFFF;
    border: 1px solid #D8E2D5;
    border-radius: 16px;
    box-shadow: 0 8px 22px rgba(6,58,37,.08);
}}
[data-testid="stChatInput"]:focus-within {{
    border-color: var(--sb-green);
    box-shadow: 0 0 0 3px rgba(11,93,59,.12), 0 8px 22px rgba(6,58,37,.08);
}}
[data-testid="stChatInput"] textarea {{ color: var(--sb-ink); }}
[data-testid="stChatInput"] button {{
    background: var(--sb-green);
    border-radius: 10px;
}}
[data-testid="stChatInput"] button:hover {{ background: var(--sb-green-dark); }}

/* ------------------------------ sources ----------------------------- */
.sb-src {{
    border-left: 3px solid var(--sb-gold);
    background: #FBF8EF;
    border-radius: 0 10px 10px 0;
    padding: 8px 12px;
    margin: 6px 0;
}}
.sb-src-title {{ font-size: .84rem; font-weight: 600; color: #3D4A38; }}
.sb-src-sub {{ font-size: .74rem; color: #6B7462; margin-top: 2px; }}
.sb-src-snippet {{ font-size: .76rem; color: #55604F; margin-top: 5px; font-style: italic; }}

/* ------------------------------ bits -------------------------------- */
.sb-meta {{
    font-size: .73rem; color: var(--sb-muted);
    letter-spacing: .02em; margin-top: 6px;
}}
.sb-note {{
    margin-top: 10px; padding: 9px 12px;
    background: #F3F6F1; border: 1px dashed #CEDBC9;
    border-radius: 10px; font-size: .78rem; color: #51604B;
}}
.sb-status {{
    display: flex; align-items: center; gap: 8px;
    font-size: .78rem; color: #DDEBE1; margin: .35rem 0 .9rem 0;
}}
.sb-dot {{
    width: 8px; height: 8px; border-radius: 50%;
    background: #9AA79C; box-shadow: 0 0 0 3px rgba(255,255,255,.10);
    flex: 0 0 auto;
}}
.sb-dot.ok   {{ background: #57D68B; box-shadow: 0 0 0 3px rgba(87,214,139,.18); }}
.sb-dot.demo {{ background: #E6C45A; box-shadow: 0 0 0 3px rgba(230,196,90,.20); }}
.sb-dot.bad  {{ background: #EF7A6E; box-shadow: 0 0 0 3px rgba(239,122,110,.20); }}
.sb-side-title {{
    font-size: .70rem; letter-spacing: .16em; text-transform: uppercase;
    color: rgba(232,241,234,.62); margin: 1.1rem 0 .45rem 0;
}}
.sb-section-label {{
    font-size: .72rem; letter-spacing: .14em; text-transform: uppercase;
    color: var(--sb-green); font-weight: 700; margin: .3rem 0 .1rem 0;
}}

/* One-click starter questions (main area) */
.st-key-suggestions {{
    gap: .42rem !important;
}}
.st-key-suggestions [data-testid="stButton"] button {{
    background: #FFFFFF;
    color: var(--sb-ink);
    border: 1px solid var(--sb-line);
    border-radius: 11px;
    text-align: left;
    justify-content: flex-start;
    padding: .38rem .8rem;
    box-shadow: 0 1px 2px rgba(6,58,37,.04);
    transition: border-color .15s ease, box-shadow .15s ease, transform .15s ease;
}}
.st-key-suggestions [data-testid="stButton"] button > div {{
    justify-content: flex-start;
    text-align: left;
}}
.st-key-suggestions [data-testid="stButton"] button p {{
    color: var(--sb-ink);
    font-size: .85rem;
    line-height: 1.35;
    text-align: left;
}}
.st-key-suggestions [data-testid="stButton"] button:hover {{
    border-color: var(--sb-green);
    box-shadow: 0 4px 14px rgba(6,58,37,.08);
    transform: translateY(-1px);
}}
.st-key-suggestions [data-testid="stButton"] button:focus:not(:active) {{
    border-color: var(--sb-green);
}}
.sb-footer {{
    margin: 12px 0 4px; padding-top: 10px;
    border-top: 1px solid var(--sb-line);
    font-size: .72rem; color: var(--sb-muted); line-height: 1.45;
}}
.sb-footer strong {{ color: #43533F; }}
</style>
"""


def inject() -> None:
    """Add the stylesheet once per rerun."""
    st.markdown(_CSS, unsafe_allow_html=True)
