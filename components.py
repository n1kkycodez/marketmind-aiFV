"""
components.py
All Streamlit-facing UI building blocks. Keep these small and composable —
app.py should mostly just call functions from this file in sequence.
"""

from __future__ import annotations
import re
import streamlit as st
import plotly.graph_objects as go

from utils import (
    format_currency, format_market_cap, format_percent, format_ratio,
    render_stars, sentiment_color, pct_change_color, safe_get, esc, safe_link,
)
from lessons import LESSONS, is_correct

REPO_URL = "https://github.com/n1kkycodez/marketmind-aiFV"


def _html(markup: str) -> str:
    """
    Collapse an HTML string to a single line before handing it to st.markdown.

    Streamlit's markdown renderer (CommonMark) treats a blank or
    whitespace-only line as the END of an HTML block. Multi-line f-strings
    with optional/empty interpolations (e.g. a delta line that's "" when
    there's no delta) create exactly that kind of blank line, which
    silently truncates rendering and dumps the remaining tags as literal
    text. Collapsing all whitespace runs to a single space makes that
    class of bug impossible.
    """
    return re.sub(r"\s+", " ", markup).strip()


def _md(markup: str) -> None:
    """st.markdown with unsafe_allow_html, always flattened via _html()."""
    st.markdown(_html(markup), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Theme / CSS
# ----------------------------------------------------------------------

def inject_custom_css() -> None:
    st.markdown(_html("""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@400;500&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Streamlit's own classes changed, so the rule above stopped matching
           and the site fell back to another font. Icons need their own font. */
        .stApp, .stApp p, .stApp li, .stApp input, .stApp button, .stApp label, .stApp textarea {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Streamlit colors and underlines links, which turned the gradient
           buttons' text blue. */
        .stApp a.mm-cta-primary, .stApp a.mm-topnav-cta { color: #ffffff !important; text-decoration: none !important; }
        .stApp a.mm-cta-secondary, .stApp a.mm-topnav-logo, .stApp a.mm-news-headline { color: var(--mm-text-primary) !important; text-decoration: none !important; }
        .stApp .mm-topnav-links a, .stApp .mm-footer-links a { color: var(--mm-text-secondary) !important; text-decoration: none !important; }
        .stApp a:focus-visible, .stApp button:focus-visible { outline: 3px solid #a78bfa !important; outline-offset: 3px; }

        #MainMenu, header, footer {visibility: hidden;}
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1360px;
        }

        :root {
            --mm-border: #eaeaea;
            --mm-bg-card: #ffffff;
            --mm-text-primary: #111111;
            --mm-text-secondary: #6b7280;
            --mm-accent: #2563eb;
            --mm-radius: 16px;
        }

        /* Kill Streamlit's default input chrome, replace with pill search */
        div[data-baseweb="input"] > div {
            border-radius: 999px !important;
            border: 1px solid var(--mm-border) !important;
            box-shadow: 0 1px 2px rgba(0,0,0,0.03) !important;
        }
        input {
            font-size: 16px !important;
        }

        .mm-card {
            background: var(--mm-bg-card);
            border: 1px solid var(--mm-border);
            border-radius: var(--mm-radius);
            padding: 22px 24px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            margin-bottom: 16px;
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }
        .mm-card:hover {
            border-color: #d8d4fb;
            box-shadow: 0 4px 14px rgba(167, 139, 250, 0.1);
        }

        .mm-logo {
            text-align: center;
            font-size: 2.6rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            margin-bottom: 0.2rem;
            color: var(--mm-text-primary);
        }
        .mm-subtitle {
            text-align: center;
            color: var(--mm-text-secondary);
            font-size: 1.05rem;
            margin-bottom: 2.2rem;
            font-weight: 500;
        }

        .mm-section-title {
            font-size: 1.05rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: var(--mm-text-primary);
            margin: 2.2rem 0 0.8rem 0;
        }

        .mm-metric-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 12px;
        }
        @media (max-width: 700px) {
            .mm-metric-grid { grid-template-columns: repeat(2, 1fr); }
        }
        .mm-metric-card {
            background: #fafafa;
            border: 1px solid var(--mm-border);
            border-radius: 14px;
            padding: 16px 18px;
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        }
        .mm-metric-card:hover {
            transform: translateY(-3px);
            border-color: transparent;
            box-shadow: 0 0 0 1.5px #a78bfa, 0 8px 20px rgba(167, 139, 250, 0.18);
        }
        .mm-metric-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--mm-text-secondary);
            margin-bottom: 6px;
        }
        .mm-metric-value {
            font-size: 1.35rem;
            font-weight: 700;
            color: var(--mm-text-primary);
            letter-spacing: -0.01em;
        }
        .mm-metric-delta {
            font-size: 0.85rem;
            font-weight: 600;
            margin-top: 2px;
        }

        .mm-header-row {
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            flex-wrap: wrap;
        }
        .mm-company-name {
            font-size: 1.6rem;
            font-weight: 700;
            letter-spacing: -0.02em;
        }
        .mm-ticker-tag {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.85rem;
            color: var(--mm-text-secondary);
            background: #f2f2f2;
            padding: 2px 8px;
            border-radius: 6px;
            margin-left: 8px;
        }
        .mm-price {
            font-size: 1.6rem;
            font-weight: 700;
        }
        .mm-price-change {
            font-size: 0.95rem;
            font-weight: 600;
            margin-left: 8px;
        }
        .mm-meta-row {
            color: var(--mm-text-secondary);
            font-size: 0.9rem;
            margin-top: 4px;
        }

        .mm-news-item {
            padding: 12px 0;
            border-bottom: 1px solid var(--mm-border);
        }
        .mm-news-item:last-child { border-bottom: none; }
        .mm-news-headline {
            font-weight: 600;
            font-size: 0.95rem;
            color: var(--mm-text-primary);
            text-decoration: none;
        }
        .mm-news-meta {
            font-size: 0.78rem;
            color: var(--mm-text-secondary);
            margin-top: 3px;
        }
        .mm-sentiment-badge {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 2px 9px;
            border-radius: 999px;
            margin-left: 8px;
        }

        .mm-rating-badge {
            display: inline-block;
            font-size: 1.6rem;
            font-weight: 800;
            letter-spacing: 0.02em;
            padding: 10px 22px;
            border-radius: 12px;
        }
        .mm-confidence {
            color: var(--mm-text-secondary);
            font-size: 0.95rem;
            margin-top: 8px;
        }

        .mm-stars-row {
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            font-size: 0.92rem;
        }
        .mm-stars {
            color: #111;
            letter-spacing: 2px;
        }

        .mm-thesis-col {
            padding: 4px 0;
        }
        .mm-thesis-title {
            font-weight: 700;
            font-size: 0.95rem;
            margin-bottom: 8px;
        }
        .mm-thesis-list li {
            margin-bottom: 6px;
            font-size: 0.9rem;
            line-height: 1.5;
        }

        div.stButton > button {
            border-radius: 999px;
            border: 1px solid var(--mm-border);
            font-weight: 600;
            padding: 6px 18px;
            transition: transform 0.2s ease, box-shadow 0.2s ease, background 0.25s ease, color 0.25s ease, border-color 0.25s ease;
        }
        div.stButton > button:hover {
            transform: scale(1.06);
            background: linear-gradient(90deg, #ff2fb8, #a78bfa, #4dd0e1) !important;
            background-size: 200% 200% !important;
            animation: mm-gradient-flow 3s ease infinite;
            color: #ffffff !important;
            border-color: transparent !important;
            box-shadow: 0 8px 22px rgba(167, 139, 250, 0.35);
        }
        div.stButton > button:active {
            transform: scale(0.97);
        }
        /* Text inside a hovered button should stay white regardless of
           Streamlit's internal markup (p tags, spans, etc. inside button) */
        div.stButton > button:hover * {
            color: #ffffff !important;
        }

        /* ---------------------------------------------------------- */
        /* MarketMind Learn: playful accent, reserved for this space  */
        /* only — Research and Explore stay clean and neutral.        */
        /* ---------------------------------------------------------- */
        :root {
            --mm-fuschia: #d6009c;
        }

        @keyframes mm-rainbow-spin {
            0%   { background-position: 0% 50%; }
            100% { background-position: 200% 50%; }
        }

        .mm-rainbow-border {
            border-radius: 20px;
            padding: 3px;
            background: linear-gradient(90deg, #ff2fb8, #ff7a59, #ffd93d, #4dd0e1, #a78bfa, #ff2fb8);
            background-size: 300% 300%;
            animation: mm-rainbow-spin 8s linear infinite;
            margin-bottom: 16px;
        }
        .mm-rainbow-border-inner {
            background: #ffffff;
            border-radius: 17px;
            padding: 22px 24px;
        }

        /* Hover-only rainbow border wrapper — same visual as the permanent
           Learn card, but the gradient stays invisible until hovered. Used
           on Research/Explore so the whole trio shares one signature
           interaction: hover = scale up + rainbow glow appears. */
        .mm-rainbow-border-hover {
            border-radius: 20px;
            padding: 3px;
            background: linear-gradient(90deg, #ff2fb8, #ff7a59, #ffd93d, #4dd0e1, #a78bfa, #ff2fb8);
            background-size: 300% 300%;
            margin-bottom: 16px;
            opacity: 0;
            transition: opacity 0.25s ease, transform 0.25s ease;
        }
        .mm-rainbow-border-hover:hover {
            opacity: 1;
            animation: mm-rainbow-spin 8s linear infinite;
            transform: scale(1.02);
        }
        .mm-rainbow-border-hover .mm-experience-card {
            border: none;
            box-shadow: none;
        }

        .mm-experience-card {
            border-radius: 20px;
            padding: 28px 26px;
            border: 1px solid var(--mm-border);
            background: #ffffff;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            height: 100%;
            min-height: 230px;
            box-sizing: border-box;
            transition: transform 0.2s ease;
        }
        .mm-experience-icon {
            font-size: 2rem;
            margin-bottom: 10px;
        }
        .mm-experience-title {
            font-size: 1.25rem;
            font-weight: 800;
            letter-spacing: -0.01em;
            margin-bottom: 6px;
        }
        .mm-experience-desc {
            color: var(--mm-text-secondary);
            font-size: 0.9rem;
            line-height: 1.5;
        }

        .mm-pill-nav button {
            border-radius: 999px !important;
        }

        /* ================================================================
           MarketMind AI landing page design system
           ================================================================ */

        /* Smooth, cheap-to-render transitions used everywhere */
        .mm-card, .mm-feature-card {
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        }

        /* Rainbow accent — used sparingly: focus rings, the Learn card,
           and the primary CTA. Everything else stays clean white/gray. */
        @keyframes mm-gradient-flow {
            0%   { background-position: 0% 50%; }
            50%  { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }
        .mm-rainbow-text {
            background: linear-gradient(90deg, #ff2fb8, #ff7a59, #ffd93d, #4dd0e1, #a78bfa, #ff2fb8);
            background-size: 300% 300%;
            animation: mm-gradient-flow 6s ease infinite;
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        div[data-baseweb="input"]:focus-within > div {
            border: 1px solid transparent !important;
            background-image: linear-gradient(#fff, #fff), linear-gradient(90deg, #ff2fb8, #4dd0e1, #a78bfa);
            background-origin: border-box;
            background-clip: padding-box, border-box;
            box-shadow: 0 0 0 3px rgba(167, 139, 250, 0.12) !important;
        }

        /* Animated background: soft floating blurred gradient blobs, CSS-only.
           Kept behind content (z-index -1) and cheap to render — only
           transform/opacity are animated, both GPU-friendly. */
        .mm-hero-bg {
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 640px;
            overflow: hidden;
            z-index: -1;
            pointer-events: none;
        }
        .mm-blob {
            position: absolute;
            border-radius: 50%;
            filter: blur(70px);
            opacity: 0.35;
        }
        @keyframes mm-float-1 {
            0%, 100% { transform: translate(0, 0); }
            50% { transform: translate(40px, 30px); }
        }
        @keyframes mm-float-2 {
            0%, 100% { transform: translate(0, 0); }
            50% { transform: translate(-30px, 40px); }
        }
        @keyframes mm-float-3 {
            0%, 100% { transform: translate(0, 0); }
            50% { transform: translate(20px, -30px); }
        }
        .mm-blob-1 {
            width: 380px; height: 380px; top: -80px; left: 5%;
            background: linear-gradient(135deg, #a78bfa, #4dd0e1);
            animation: mm-float-1 14s ease-in-out infinite;
        }
        .mm-blob-2 {
            width: 320px; height: 320px; top: 60px; right: 8%;
            background: linear-gradient(135deg, #ff7a59, #ffd93d);
            animation: mm-float-2 16s ease-in-out infinite;
        }
        .mm-blob-3 {
            width: 260px; height: 260px; top: 260px; left: 38%;
            background: linear-gradient(135deg, #ff2fb8, #a78bfa);
            animation: mm-float-3 12s ease-in-out infinite;
        }

        /* Staggered fade-in-on-load. Streamlit re-renders the whole page on
           every interaction, so a true scroll-triggered reveal (which needs
           IntersectionObserver JS — not reliably executable inside
           st.markdown) isn't practical here without extra plumbing. This is
           the honest, working substitute: everything gracefully fades up
           the moment its section renders. */
        @keyframes mm-fade-up {
            from { opacity: 0; transform: translateY(14px); }
            to   { opacity: 1; transform: translateY(0); }
        }
        .mm-fade { animation: mm-fade-up 0.6s ease both; }
        .mm-fade-1 { animation-delay: 0.05s; }
        .mm-fade-2 { animation-delay: 0.15s; }
        .mm-fade-3 { animation-delay: 0.25s; }
        .mm-fade-4 { animation-delay: 0.35s; }

        /* Hero */
        .mm-hero-wrap {
            position: relative;
            min-height: 78vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            padding: 2rem 1rem;
        }
        .mm-hero-logo {
            font-size: 4rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            margin-bottom: 0.4rem;
        }
        .mm-hero-tagline {
            font-size: 1.5rem;
            font-weight: 600;
            color: var(--mm-text-primary);
            margin-bottom: 1rem;
            letter-spacing: -0.01em;
        }
        .mm-hero-desc {
            max-width: 620px;
            color: var(--mm-text-secondary);
            font-size: 1.05rem;
            line-height: 1.6;
            margin: 0 auto 2rem auto;
        }
        .mm-cta-row {
            display: flex;
            gap: 14px;
            justify-content: center;
            flex-wrap: wrap;
        }
        .mm-cta-primary {
            display: inline-block;
            padding: 14px 32px;
            border-radius: 999px;
            font-weight: 700;
            font-size: 1rem;
            text-decoration: none;
            color: #ffffff;
            background: linear-gradient(90deg, #ff2fb8, #a78bfa, #4dd0e1);
            background-size: 200% 200%;
            animation: mm-gradient-flow 6s ease infinite;
            box-shadow: 0 4px 16px rgba(167, 139, 250, 0.35);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .mm-cta-secondary {
            display: inline-block;
            padding: 14px 32px;
            border-radius: 999px;
            font-weight: 600;
            font-size: 1rem;
            text-decoration: none;
            color: var(--mm-text-primary);
            border: 1px solid var(--mm-border);
            background: #ffffff;
            transition: transform 0.18s ease, border-color 0.18s ease;
        }
        .mm-cta-secondary:hover {
            transform: scale(1.03);
            border-color: #a78bfa;
        }
        .mm-cta-note {
            display: block;
            margin-top: 6px;
            font-size: 0.75rem;
            color: var(--mm-text-secondary);
        }

        /* Section scaffolding */
        .mm-section {
            max-width: 1360px;
            margin: 0 auto;
            padding: 4rem 1rem;
        }
        .mm-section-narrow {
            max-width: 720px;
            margin: 0 auto;
            padding: 3rem 1rem;
            text-align: center;
        }
        .mm-eyebrow {
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--mm-text-secondary);
            text-align: center;
            margin-bottom: 0.6rem;
        }
        .mm-h2 {
            font-size: 2rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            text-align: center;
            margin-bottom: 0.8rem;
        }
        .mm-h2-desc {
            text-align: center;
            color: var(--mm-text-secondary);
            font-size: 1.02rem;
            line-height: 1.6;
            max-width: 640px;
            margin: 0 auto 2.4rem auto;
        }

        /* Feature cards */
        .mm-feature-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
        }
        @media (max-width: 900px) {
            .mm-feature-grid { grid-template-columns: repeat(2, 1fr); }
        }
        .mm-feature-card {
            background: #ffffff;
            border: 1px solid var(--mm-border);
            border-radius: 16px;
            padding: 22px 20px;
        }
        .mm-feature-card:hover {
            transform: translateY(-4px);
            box-shadow: 0 10px 28px rgba(0,0,0,0.07);
            border-color: #d8d4fb;
        }
        .mm-feature-icon {
            font-size: 1.5rem;
            margin-bottom: 10px;
        }
        .mm-feature-title {
            font-weight: 700;
            font-size: 0.95rem;
            margin-bottom: 4px;
        }
        .mm-feature-desc {
            font-size: 0.82rem;
            color: var(--mm-text-secondary);
            line-height: 1.5;
        }

        /* Timeline */
        .mm-timeline {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            flex-wrap: wrap;
            margin-top: 2rem;
        }
        .mm-timeline-step {
            background: #ffffff;
            border: 1px solid var(--mm-border);
            border-radius: 14px;
            padding: 18px 26px;
            text-align: center;
            min-width: 150px;
        }
        .mm-timeline-step:hover {
            transform: translateY(-3px);
            border-color: #d8d4fb;
        }
        .mm-timeline-num {
            font-size: 0.72rem;
            font-weight: 700;
            color: #a78bfa;
            letter-spacing: 0.05em;
            margin-bottom: 4px;
        }
        .mm-timeline-label {
            font-weight: 700;
            font-size: 0.95rem;
        }
        .mm-timeline-arrow {
            font-size: 1.3rem;
            color: var(--mm-border);
        }

        /* Trusted sources */
        .mm-source-row {
            display: flex;
            justify-content: center;
            gap: 14px;
            flex-wrap: wrap;
        }
        .mm-source-badge {
            padding: 10px 20px;
            border-radius: 999px;
            border: 1px solid var(--mm-border);
            font-weight: 600;
            font-size: 0.85rem;
            color: var(--mm-text-secondary);
            background: #fafafa;
        }

        /* Creator section */
        .mm-creator-card {
            max-width: 640px;
            margin: 0 auto;
            background: #fafafa;
            border: 1px solid var(--mm-border);
            border-radius: 20px;
            padding: 32px;
            text-align: center;
        }
        .mm-creator-avatar {
            width: 64px; height: 64px;
            border-radius: 50%;
            background: linear-gradient(135deg, #ff2fb8, #a78bfa, #4dd0e1);
            margin: 0 auto 14px auto;
            display: flex; align-items: center; justify-content: center;
            font-weight: 800; color: #fff; font-size: 1.4rem;
        }
        .mm-creator-name {
            font-weight: 800;
            font-size: 1.15rem;
        }
        .mm-creator-role {
            color: var(--mm-text-secondary);
            font-size: 0.88rem;
            margin-bottom: 12px;
        }
        .mm-creator-bio {
            font-size: 0.92rem;
            line-height: 1.6;
            color: var(--mm-text-primary);
        }

        /* Footer */
        .mm-footer {
            border-top: 1px solid var(--mm-border);
            margin-top: 3rem;
            padding: 2.5rem 1rem 1.5rem 1rem;
            text-align: center;
        }
        .mm-footer-links {
            display: flex;
            justify-content: center;
            gap: 24px;
            flex-wrap: wrap;
            margin-bottom: 14px;
            font-size: 0.88rem;
        }
        .mm-footer-links a {
            color: var(--mm-text-secondary);
            text-decoration: none;
        }
        .mm-footer-links a:hover {
            color: var(--mm-text-primary);
        }
        .mm-footer-version {
            font-size: 0.75rem;
            color: var(--mm-text-secondary);
        }

        /* Staged loader: clean solid-color progress bar + narrated caption,
           inspired by "AI pipeline stage" loading UX. Several selectors
           are targeted since Streamlit's internal progress-bar DOM
           structure has shifted across versions — if your installed
           version doesn't match, the bar still works, it just keeps
           Streamlit's default fill. */
        div[data-testid="stProgress"] > div > div {
            background: #f2f2f2 !important;
            border-radius: 999px !important;
            height: 6px !important;
        }
        div[data-testid="stProgress"] > div > div > div {
            background: var(--mm-text-primary) !important;
            border-radius: 999px !important;
        }
        .mm-loader-caption {
            font-size: 0.85rem;
            color: var(--mm-text-secondary);
            margin-top: 6px;
            font-weight: 500;
        }

        /* Sticky glassmorphism nav — real position:sticky, always present
           from the top rather than JS-triggered "appear after N px
           scrolled" (that exact behavior needs scroll-listener JS, which
           Streamlit's HTML renderer strips). The blur means it reads as
           part of the hero at the very top and becomes a clean glass bar
           once whiter content scrolls underneath it. */
        .mm-topnav {
            position: sticky;
            top: 0;
            z-index: 999;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px 22px;
            margin: 0 auto 1rem auto;
            max-width: 1360px;
            border-radius: 16px;
            background: rgba(255, 255, 255, 0.65);
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid rgba(234, 234, 234, 0.8);
        }
        .mm-topnav-logo {
            display: flex;
            align-items: center;
            gap: 10px;
            font-weight: 800;
            font-size: 1.05rem;
            text-decoration: none;
            color: var(--mm-text-primary);
        }
        .mm-logo-mark {
            width: 28px; height: 28px;
            border-radius: 8px;
            background: linear-gradient(135deg, #ff2fb8, #a78bfa, #4dd0e1);
            display: flex; align-items: center; justify-content: center;
            color: #fff; font-weight: 800; font-size: 0.85rem;
            flex-shrink: 0;
        }
        .mm-topnav-links {
            display: flex;
            align-items: center;
            gap: 22px;
        }
        .mm-topnav-links a {
            font-size: 0.88rem;
            font-weight: 600;
            color: var(--mm-text-secondary);
            text-decoration: none;
        }
        .mm-topnav-links a:hover {
            color: var(--mm-text-primary);
        }
        .mm-topnav-cta {
            padding: 8px 18px;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.85rem;
            color: #fff;
            text-decoration: none;
            background: linear-gradient(90deg, #ff2fb8, #a78bfa, #4dd0e1);
            background-size: 200% 200%;
            animation: mm-gradient-flow 6s ease infinite;
        }

        /* Stronger glow on the primary CTA — the "expensive" detail */
        .mm-cta-primary:hover {
            transform: scale(1.04);
            box-shadow: 0 0 0 1px rgba(255,255,255,0.4) inset,
                        0 8px 20px rgba(255, 47, 184, 0.25),
                        0 8px 28px rgba(167, 139, 250, 0.35),
                        0 8px 28px rgba(77, 208, 225, 0.25);
        }

        .mm-social-proof {
            margin-top: 0.6rem;
            font-size: 0.85rem;
            color: var(--mm-text-secondary);
            font-weight: 500;
        }

        /* Product showcase (screenshots) */
        .mm-showcase-placeholder {
            aspect-ratio: 16 / 10;
            border-radius: 14px;
            background: linear-gradient(135deg, #fafafa, #f2f2f2);
            border: 1px dashed var(--mm-border);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            color: var(--mm-text-secondary);
            font-size: 0.85rem;
            text-align: center;
            padding: 1rem;
        }

        /* Final CTA band */
        .mm-final-cta {
            text-align: center;
            background: linear-gradient(135deg, #fdf2ff, #f2f9ff);
            border-radius: 24px;
            padding: 3.5rem 1.5rem;
            margin: 1rem auto 2rem auto;
            max-width: 1360px;
        }
        .mm-final-cta .mm-h2 { margin-bottom: 0.4rem; }

        .mm-lesson p { margin: 0 0 0.8rem 0; line-height: 1.6; max-width: 68ch; }
        .mm-lesson-example {
            background: #fafafa; border-radius: 12px; padding: 14px 16px;
            line-height: 1.55; max-width: 68ch; margin-bottom: 0.8rem;
        }
        .mm-badges { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 1rem; }
        .mm-badge {
            border: 1px solid var(--mm-border); border-radius: 14px; padding: 10px 16px;
            font-size: 0.88rem; background: #ffffff;
        }
        .mm-badge b { display: block; }
        .mm-badge span { color: var(--mm-text-secondary); }
        .mm-badge-locked { background: #fafafa; }
        .mm-badge-locked .mm-badge-icon { filter: grayscale(1); opacity: 0.45; }
        .mm-score-part {
            display: grid; grid-template-columns: 1fr auto 3.5rem; gap: 14px;
            padding: 9px 0; border-bottom: 1px solid var(--mm-border); font-size: 0.92rem; text-align: left;
        }
        .mm-score-part:last-child { border-bottom: none; }
        .mm-score-part b { text-align: right; }
        .mm-note { color: var(--mm-text-secondary); font-size: 0.85rem; line-height: 1.5; margin-top: 10px; }

        @media (max-width: 700px) {
            .mm-hero-logo { font-size: 2.7rem; }
            .mm-hero-tagline { font-size: 1.2rem; }
            .mm-hero-wrap { min-height: 60vh; }
            .mm-topnav-links { display: none; }
            .mm-section { padding: 2.5rem 0.5rem; }
            .mm-feature-grid { grid-template-columns: 1fr; }
        }
        @media (prefers-reduced-motion: reduce) {
            .stApp *, .stApp *::before { animation: none !important; transition: none !important; }
        }
        </style>
        """), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Experience switcher (Research / Learn / Explore)
# ----------------------------------------------------------------------

def render_main_nav(experience: str | None, page: str, watchlist_count: int = 0, portfolio_count: int = 0) -> None:
    """
    One single nav row for the whole app, replacing what used to be two
    stacked rows (top-level experience switcher + a second Research-only
    sub-nav). Logo on the left, the three experiences always visible in
    the middle, and — only while inside Research — a couple of smaller,
    visually lighter secondary links on the right so they don't compete
    for attention with the three main experiences.
    """
    if experience == "research":
        logo_col, r_col, l_col, e_col, watch_col, portfolio_col = st.columns([2.4, 1.6, 1.6, 1.6, 1.5, 1.5])
    else:
        logo_col, r_col, l_col, e_col = st.columns([3, 2, 2, 2])

    with logo_col:
        if st.button("MarketMind", key="nav_logo"):
            st.session_state["experience"] = None
            st.session_state["page"] = "home"
            st.rerun()
    with r_col:
        if st.button("📈 Research", key="nav_research", width="stretch",
                     type="primary" if experience == "research" else "secondary"):
            st.session_state["experience"] = "research"
            st.session_state["page"] = "home"
            st.rerun()
    with l_col:
        if st.button("🎓 Learn", key="nav_learn", width="stretch",
                     type="primary" if experience == "learn" else "secondary"):
            st.session_state["experience"] = "learn"
            st.rerun()
    with e_col:
        if st.button("🔍 Explore", key="nav_explore", width="stretch",
                     type="primary" if experience == "explore" else "secondary"):
            st.session_state["experience"] = "explore"
            st.rerun()

    if experience == "research":
        with watch_col:
            label = f"★ ({watchlist_count})" if watchlist_count else "☆ Watchlist"
            if st.button(label, key="nav_watchlist", width="stretch",
                         type="primary" if page == "watchlist" else "secondary"):
                st.session_state["page"] = "watchlist"
                st.rerun()
        with portfolio_col:
            label = f"Portfolio ({portfolio_count})" if portfolio_count else "Portfolio"
            if st.button(label, key="nav_portfolio", width="stretch",
                         type="primary" if page == "portfolio" else "secondary"):
                st.session_state["page"] = "portfolio"
                st.rerun()

    st.markdown(_html("<div style='height:8px'></div>"), unsafe_allow_html=True)


def render_landing_page() -> None:
    """
    The full marketing landing page — sticky nav, hero, animated background,
    product cards, explainer sections, feature grid, final CTA and footer.
    Only list features here that the app really has.
    """
    # --- Sticky glassmorphism nav ---------------------------------------
    st.markdown(_html("""
        <div class="mm-topnav">
            <a href="#" class="mm-topnav-logo">
                <div class="mm-logo-mark">M</div>
                MarketMind AI
            </a>
            <div class="mm-topnav-links">
                <a href="#mm-products">Research</a>
                <a href="#mm-products">Learn</a>
                <a href="#mm-products">Explore</a>
                <a href="#mm-about">About</a>
                <a href="https://github.com/n1kkycodez/marketmind-aiFV" target="_blank">GitHub</a>
            </div>
            <a href="#mm-products" class="mm-topnav-cta">Get Started</a>
        </div>
        """), unsafe_allow_html=True)

    # --- Hero ---------------------------------------------------------
    st.markdown(_html("""
        <div class="mm-hero-wrap mm-fade">
            <div class="mm-hero-bg">
                <div class="mm-blob mm-blob-1"></div>
                <div class="mm-blob mm-blob-2"></div>
                <div class="mm-blob mm-blob-3"></div>
            </div>
            <div class="mm-hero-logo">MarketMind <span class="mm-rainbow-text">AI</span></div>
            <div class="mm-hero-tagline">Research Smarter. Learn Faster. Invest Better.</div>
            <div class="mm-hero-desc">
                Look up a company, see why it scores the way it does, then practice
                with $5,000 in virtual cash.
            </div>
            <div class="mm-cta-row">
                <a href="#mm-products" class="mm-cta-primary">Get Started</a>
                <a href="https://github.com/n1kkycodez/marketmind-aiFV" target="_blank" class="mm-cta-secondary">View the Code</a>
            </div>
            <div class="mm-social-proof">Free to use. No account needed.</div>
        </div>
        """), unsafe_allow_html=True)

    # --- Why MarketMind AI (right after the hero) ------------------------
    st.markdown(_html("""
        <div id="mm-about" class="mm-section-narrow mm-fade mm-fade-1">
            <div class="mm-eyebrow">Why another investing platform?</div>
            <div class="mm-h2" style="font-size:1.6rem;">Most platforms overwhelm beginners.</div>
            <div class="mm-h2-desc">
                MarketMind shows its work. Every company score lists the points it added,
                the points it took away and the number behind each one.
            </div>
        </div>
        """), unsafe_allow_html=True)

    # --- Product cards --------------------------------------------------
    st.markdown(_html("<div id='mm-products'></div>"), unsafe_allow_html=True)
    st.markdown(_html("""
        <div class="mm-section mm-fade mm-fade-1">
            <div class="mm-eyebrow">Three products, one platform</div>
            <div class="mm-h2">Choose your experience</div>
        </div>
        """), unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(_html("""
            <div class="mm-experience-card">
                <div class="mm-experience-icon">📈</div>
                <div class="mm-experience-title">MarketMind Research</div>
                <div class="mm-experience-desc">Search a company for its key numbers, price chart, scored
                headlines, bull and bear points, and a score you can check line by line.</div>
            </div>
            """), unsafe_allow_html=True)
        if st.button("Enter Research", key="choose_research", width="stretch", type="primary"):
            st.session_state["experience"] = "research"
            st.session_state["page"] = "home"
            st.rerun()

    with col2:
        st.markdown(_html("""
            <div class="mm-rainbow-border">
                <div class="mm-rainbow-border-inner mm-experience-card" style="border:none; box-shadow:none;">
                    <div class="mm-experience-icon">🎓</div>
                    <div class="mm-experience-title">MarketMind Learn</div>
                    <div class="mm-experience-desc">Six short lessons with quizzes and badges, plus a
                    $5,000 virtual portfolio that trades at real market prices.</div>
                </div>
            </div>
            """), unsafe_allow_html=True)
        if st.button("Enter Learn", key="choose_learn", width="stretch", type="primary"):
            st.session_state["experience"] = "learn"
            st.rerun()

    with col3:
        st.markdown(_html("""
            <div class="mm-experience-card">
                <div class="mm-experience-icon">🔍</div>
                <div class="mm-experience-title">MarketMind Explore</div>
                <div class="mm-experience-desc">Browse AI companies, chipmakers, dividend payers, ETFs
                and today’s biggest movers when you don’t have a ticker in mind.</div>
            </div>
            """), unsafe_allow_html=True)
        if st.button("Enter Explore", key="choose_explore", width="stretch", type="primary"):
            st.session_state["experience"] = "explore"
            st.rerun()

    # --- How it works timeline -------------------------------------------
    st.markdown(_html("""
        <div class="mm-section mm-fade mm-fade-2" style="padding-top:1rem;">
            <div class="mm-eyebrow">How it works</div>
            <div class="mm-h2">From a ticker to a clearer picture</div>
            <div class="mm-timeline">
                <div class="mm-timeline-step">
                    <div class="mm-timeline-num">STEP 1</div>
                    <div class="mm-timeline-label">Search</div>
                </div>
                <div class="mm-timeline-arrow">→</div>
                <div class="mm-timeline-step">
                    <div class="mm-timeline-num">STEP 2</div>
                    <div class="mm-timeline-label">Analyze</div>
                </div>
                <div class="mm-timeline-arrow">→</div>
                <div class="mm-timeline-step">
                    <div class="mm-timeline-num">STEP 3</div>
                    <div class="mm-timeline-label">Understand</div>
                </div>
                <div class="mm-timeline-arrow">→</div>
                <div class="mm-timeline-step">
                    <div class="mm-timeline-num">STEP 4</div>
                    <div class="mm-timeline-label">Practice</div>
                </div>
            </div>
        </div>
        """), unsafe_allow_html=True)

    # --- Features grid ----------------------------------------------------
    features = [
        ("🧮", "Explainable Score", "Strong, mixed or weak, with every point shown."),
        ("⚖️", "Bull and Bear Points", "Each point appears only when the company's numbers support it."),
        ("📰", "News Sentiment", "Recent headlines scored positive, neutral or negative."),
        ("📈", "Interactive Charts", "Price history from one day to five years."),
        ("🥊", "Peer Comparison", "Growth, margins and P/E next to close competitors."),
        ("📊", "Portfolio Analysis", "Sector mix, largest position and market sensitivity."),
        ("💵", "Paper Trading", "Average cost, realized gains and full trade history."),
        ("🎓", "Lessons and Badges", "Six short lessons that end in a quiz."),
    ]
    cards_html = "".join(f"""
        <div class="mm-feature-card">
            <div class="mm-feature-icon">{icon}</div>
            <div class="mm-feature-title">{title}</div>
            <div class="mm-feature-desc">{desc}</div>
        </div>
        """ for icon, title, desc in features)
    st.markdown(_html(f"""
        <div class="mm-section mm-fade mm-fade-2">
            <div class="mm-eyebrow">Everything in one place</div>
            <div class="mm-h2">What you can do here</div>
            <div style="height:1.5rem;"></div>
            <div class="mm-feature-grid">{cards_html}</div>
        </div>
        """), unsafe_allow_html=True)

    # --- Trusted data sources ----------------------------------------------
    st.markdown(_html("""
        <div class="mm-section-narrow mm-fade mm-fade-3">
            <div class="mm-eyebrow">Where the data comes from</div>
            <div class="mm-source-row">
                <span class="mm-source-badge">Yahoo Finance</span>
                <span class="mm-source-badge">Google News</span>
            </div>
        </div>
        """), unsafe_allow_html=True)

    # --- Meet the creator ----------------------------------------------------
    st.markdown(_html("""
        <div class="mm-section-narrow mm-fade mm-fade-3">
            <div class="mm-eyebrow">Meet the Creator</div>
            <div class="mm-creator-card">
                <div class="mm-creator-avatar">NC</div>
                <div class="mm-creator-name">Nikhil Channamraju</div>
                <div class="mm-creator-role">UNC-Chapel Hill, studying computer science and business</div>
                <div class="mm-creator-bio">
                    I built MarketMind to make company research easier to follow for people who are
                    new to investing.
                </div>
            </div>
        </div>
        """), unsafe_allow_html=True)

    # --- Final CTA --------------------------------------------------------
    st.markdown(_html("""
        <div class="mm-final-cta mm-fade mm-fade-4">
            <div class="mm-h2">Ready to research smarter?</div>
            <div class="mm-h2-desc">Pick any company you already know.</div>
        </div>
        """), unsafe_allow_html=True)
    _, cta_col, _ = st.columns([2, 1, 2])
    with cta_col:
        if st.button("Launch Research", key="final_cta_launch", width="stretch", type="primary"):
            st.session_state["experience"] = "research"
            st.session_state["page"] = "home"
            st.rerun()

    # --- Footer ----------------------------------------------------------
    st.markdown(_html("""
        <div class="mm-footer mm-fade mm-fade-4">
            <div class="mm-footer-links">
                <a href="#mm-products">Research</a>
                <a href="#mm-products">Learn</a>
                <a href="#mm-products">Explore</a>
                <a href="https://github.com/n1kkycodez/marketmind-aiFV" target="_blank">GitHub</a>
            </div>
            <div class="mm-footer-version">MarketMind AI v3.1. For education only, not financial advice. Prices may be delayed.</div>
        </div>
        """), unsafe_allow_html=True)





# ----------------------------------------------------------------------
# Navigation
# ----------------------------------------------------------------------

# ----------------------------------------------------------------------
# Watchlist page
# ----------------------------------------------------------------------

def render_watchlist_page(rows: list[dict]) -> None:
    render_section_title("Your Watchlist")

    if not rows:
        st.markdown(_html(
            "<div class='mm-card'>Your watchlist is empty. Search a company and tap "
            "\u201cAdd to Watchlist\u201d on its page to save it here.</div>"
        ), unsafe_allow_html=True)
        return

    for row in rows:
        c1, c2, c3, c4 = st.columns([4, 2, 1, 1])
        with c1:
            st.markdown(_html(f"""
                <div style="padding-top:10px;">
                    <span style="font-weight:700; font-family:'IBM Plex Mono', monospace;">{row['ticker']}</span>
                    <span style="color:var(--mm-text-secondary); margin-left:8px;">{esc(row['name'])}</span>
                </div>
                """), unsafe_allow_html=True)
        with c2:
            color = pct_change_color(row["pct_change"])
            arrow = "▲" if (row["pct_change"] or 0) >= 0 else "▼"
            price_str = format_currency(row["price"]) if row["price"] else "—"
            pct_str = format_percent(row["pct_change"]) if row["pct_change"] is not None else "—"
            st.markdown(_html(f"""
                <div style="padding-top:10px; text-align:right;">
                    <span style="font-weight:600;">{price_str}</span>
                    <span style="color:{color}; font-weight:700; margin-left:6px;">{arrow} {pct_str}</span>
                </div>
                """), unsafe_allow_html=True)
        with c3:
            if st.button("View", key=f"view_{row['ticker']}", width="stretch"):
                st.session_state["ticker"] = row["ticker"]
                st.session_state["page"] = "company"
                st.session_state["price_range"] = "1Y"
                st.rerun()
        with c4:
            if st.button("Remove", key=f"remove_{row['ticker']}", width="stretch"):
                from data import remove_from_watchlist
                remove_from_watchlist(row["ticker"])
                st.rerun()


# ----------------------------------------------------------------------
# Home page
# ----------------------------------------------------------------------

def render_home_hero() -> str | None:
    st.markdown(_html("<div style='height: 4vh'></div>"), unsafe_allow_html=True)
    st.markdown(_html("<div class='mm-logo'>MarketMind</div>"), unsafe_allow_html=True)
    st.markdown(_html("<div class='mm-subtitle'>Company research that shows its work</div>"), unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        query = st.text_input(
            "search", placeholder="Search Apple, NVIDIA, Tesla...",
            label_visibility="collapsed", key="home_search",
        )
    return query.strip() if query else None


def render_market_pulse(summary_text: str) -> None:
    render_section_title("Today's Market")
    st.markdown(_html(f"<div class='mm-card'>{esc(summary_text)}</div>"), unsafe_allow_html=True)


def render_index_cards(indices: list[dict]) -> None:
    render_section_title("Markets")
    if not indices:
        st.markdown(_html("<div class='mm-card'>Yahoo Finance isn't responding right now. Try again in a minute. Company search may still work.</div>"), unsafe_allow_html=True)
        return

    cols = st.columns(len(indices))
    for col, idx in zip(cols, indices):
        color = pct_change_color(idx["pct_change"])
        arrow = "▲" if (idx["pct_change"] or 0) >= 0 else "▼"
        with col:
            st.markdown(_html(f"""
                <div class="mm-metric-card">
                    <div class="mm-metric-label">{idx['name']}</div>
                    <div class="mm-metric-value">{idx['price']:,.0f}</div>
                    <div class="mm-metric-delta" style="color:{color}">{arrow} {format_percent(idx['pct_change'])}</div>
                </div>
                """), unsafe_allow_html=True)


def render_sector_performance(sectors: list[dict]) -> None:
    render_section_title("Sector Performance")
    if not sectors:
        st.markdown(_html("<div class='mm-card'>Sector data unavailable right now.</div>"), unsafe_allow_html=True)
        return

    max_abs = max((abs(s["pct_change"] or 0) for s in sectors), default=0.01) or 0.01
    rows = ""
    for s in sectors:
        pct = s["pct_change"] or 0
        color = pct_change_color(pct)
        width_pct = min(100, (abs(pct) / max_abs) * 100)
        # bar grows from center-left, red bars implicitly shown via color, not direction
        rows += f"""
        <div style="display:flex; align-items:center; justify-content:space-between; padding:9px 0; border-bottom:1px solid var(--mm-border);">
            <span style="font-size:0.9rem; font-weight:600; width:min(200px, 38%);">{s['sector']}</span>
            <div style="flex:1; background:#f2f2f2; border-radius:6px; height:8px; margin:0 14px; overflow:hidden;">
                <div style="width:{width_pct:.0f}%; background:{color}; height:100%; border-radius:6px;"></div>
            </div>
            <span style="font-size:0.9rem; font-weight:700; color:{color}; width:70px; text-align:right;">{format_percent(pct)}</span>
        </div>
        """
    st.markdown(_html(f"<div class='mm-card'>{rows}</div>"), unsafe_allow_html=True)


def _mover_row(ticker: str, name: str, price: float, pct: float) -> str:
    color = pct_change_color(pct)
    arrow = "▲" if pct >= 0 else "▼"
    return f"""
    <div style="display:flex; align-items:center; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--mm-border);">
        <div>
            <span style="font-weight:700; font-family:'IBM Plex Mono', monospace; font-size:0.85rem;">{ticker}</span>
            <span style="color:var(--mm-text-secondary); font-size:0.82rem; margin-left:8px;">{esc(name)}</span>
        </div>
        <div style="text-align:right;">
            <span style="font-weight:600; font-size:0.9rem;">{format_currency(price)}</span>
            <span style="color:{color}; font-weight:700; font-size:0.85rem; margin-left:8px;">{arrow} {format_percent(pct)}</span>
        </div>
    </div>
    """


def render_movers(movers: dict) -> None:
    render_section_title("Market Movers")
    st.caption("Among 50 large, widely held companies, not the whole market.")
    tab1, tab2, tab3 = st.tabs(["Biggest Gainers", "Biggest Losers", "Most Active"])

    with tab1:
        rows = "".join(_mover_row(r["ticker"], r["name"], r["price"], r["pct_change"]) for r in movers["gainers"])
        st.markdown(_html(f"<div class='mm-card'>{rows or 'No data available.'}</div>"), unsafe_allow_html=True)
    with tab2:
        rows = "".join(_mover_row(r["ticker"], r["name"], r["price"], r["pct_change"]) for r in movers["losers"])
        st.markdown(_html(f"<div class='mm-card'>{rows or 'No data available.'}</div>"), unsafe_allow_html=True)
    with tab3:
        rows = "".join(_mover_row(r["ticker"], r["name"], r["price"], r["pct_change"]) for r in movers["most_active"])
        st.markdown(_html(f"<div class='mm-card'>{rows or 'No data available.'}</div>"), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Company header
# ----------------------------------------------------------------------

def render_company_header(info: dict, ticker: str, price: float | None, pct_change: float | None) -> None:
    name = safe_get(info, "longName", ticker)
    exchange = safe_get(info, "exchange", "—")
    sector = safe_get(info, "sector", "—")
    industry = safe_get(info, "industry", "—")
    color = pct_change_color(pct_change)
    arrow = "▲" if (pct_change or 0) >= 0 else "▼"

    st.markdown(_html(f"""
        <div class="mm-card">
            <div class="mm-header-row">
                <div>
                    <span class="mm-company-name">{esc(name)}</span>
                    <span class="mm-ticker-tag">{esc(ticker.upper())}</span>
                </div>
                <div>
                    <span class="mm-price">{format_currency(price)}</span>
                    <span class="mm-price-change" style="color:{color}">
                        {arrow} {format_percent(abs(pct_change) if pct_change is not None else None, already_pct=False)}
                    </span>
                </div>
            </div>
            <div class="mm-meta-row">{esc(exchange)} &nbsp;·&nbsp; {esc(sector)} &nbsp;·&nbsp; {esc(industry)}</div>
        </div>
        """), unsafe_allow_html=True)


def render_company_facts(info: dict) -> None:
    facts = {
        "CEO": next((o.get("name", "—") for o in info.get("companyOfficers") or []
                     if re.search(r"\bCEO\b|Chief Executive", o.get("title") or "")), "—"),
        "Employees": f"{info.get('fullTimeEmployees'):,}" if info.get("fullTimeEmployees") else "—",
        "Country": safe_get(info, "country", "—"),
        "Website": safe_get(info, "website", "—"),
    }
    cols = st.columns(4)
    for col, (label, value) in zip(cols, facts.items()):
        with col:
            st.markdown(_html(f"""<div class="mm-metric-card">
                    <div class="mm-metric-label">{label}</div>
                    <div class="mm-metric-value" style="font-size:0.95rem; word-break:break-word;">{esc(value)}</div>
                </div>"""), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Staged progress loader
# ----------------------------------------------------------------------
# Inspired by a "narrated" loading pattern: instead of a bare spinner, show
# a thin progress bar plus a caption that advances through named pipeline
# stages ("Initialization", "Data Retrieval", "Compilation"...). The key
# difference from a purely cosmetic version: each stage's percentage only
# advances once its real work function actually finishes, so this never
# adds artificial delay — it's genuine progress, just narrated.

class StagedLoader:
    def __init__(self):
        self._bar = st.progress(0)
        self._caption = st.empty()

    def run_stage(self, label: str, fn):
        """Renders `label` as the current stage, runs fn(), then returns
        its result. Call this once per stage, in order."""
        self._caption.markdown(
            _html(f"<div class='mm-loader-caption'>{label}</div>"),
            unsafe_allow_html=True,
        )
        result = fn()
        return result

    def advance(self, pct: int):
        self._bar.progress(min(100, max(0, pct)))

    def done(self):
        self._bar.progress(100)
        self._bar.empty()
        self._caption.empty()


def run_staged(stages: list[tuple[str, "callable"]]):
    """
    Convenience wrapper: stages is a list of (label, work_fn) pairs, run in
    order with the progress bar advancing evenly between them. Returns the
    list of results in the same order.

    Example:
        info, hist, news = run_staged([
            ("Initialization — Pulling real-time quote and identifiers...", lambda: get_ticker_info(ticker)),
            ("Data Retrieval — Fetching price history and financials...", lambda: get_price_history(ticker)),
            ("Intelligence — Scanning news and analyst sentiment...", lambda: get_news(ticker)),
        ])
    """
    loader = StagedLoader()
    results = []
    n = len(stages)
    for i, (label, fn) in enumerate(stages):
        loader.advance(int((i / n) * 100))
        results.append(loader.run_stage(label, fn))
    loader.done()
    return results


# ----------------------------------------------------------------------
# Executive summary
# ----------------------------------------------------------------------

def render_section_title(title: str) -> None:
    st.markdown(_html(f"<div class='mm-section-title'>{title}</div>"), unsafe_allow_html=True)


def render_executive_summary(summary_text: str) -> None:
    render_section_title("Summary")
    st.markdown(_html(f"<div class='mm-card'>{esc(summary_text)}</div>"), unsafe_allow_html=True)


def render_ai_summary(text: str) -> None:
    st.markdown(_html(f"""
        <div class="mm-card">
            {esc(text)}
            <div class="mm-note">Written by an AI model from the data on this page. Every number was
            checked against that data, but the wording can still be wrong.</div>
        </div>
        """), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Financial snapshot
# ----------------------------------------------------------------------

def metric_card(label: str, value: str, delta: str | None = None, delta_color: str = "#6b7280") -> str:
    delta_html = f"<div class='mm-metric-delta' style='color:{delta_color}'>{delta}</div>" if delta else ""
    return f"""<div class="mm-metric-card">
        <div class="mm-metric-label">{label}</div>
        <div class="mm-metric-value">{value}</div>
        {delta_html}
    </div>"""


def render_financial_snapshot(info: dict, price: float | None, pct_change: float | None) -> None:
    render_section_title("Financial Snapshot")

    cards = [
        ("Current Price", format_currency(price)),
        ("Market Cap", format_market_cap(info.get("marketCap"))),
        ("P/E Ratio", format_ratio(info.get("trailingPE"))),
        ("EPS", format_currency(info.get("trailingEps"))),
        ("Revenue (TTM)", format_market_cap(info.get("totalRevenue"))),
        ("Dividend Yield", format_percent(info.get("dividendYield"), already_pct=True) if info.get("dividendYield") else "—"),
        ("52 Week High", format_currency(info.get("fiftyTwoWeekHigh"))),
        ("52 Week Low", format_currency(info.get("fiftyTwoWeekLow"))),
    ]

    html = "<div class='mm-metric-grid'>" + "".join(metric_card(l, v) for l, v in cards) + "</div>"
    st.markdown(_html(html), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Price chart
# ----------------------------------------------------------------------

def render_price_chart(hist_df, range_label: str) -> None:
    render_section_title("Price Chart")

    ranges = ["1D", "1M", "6M", "1Y", "5Y"]
    cols = st.columns(len(ranges))
    for c, r in zip(cols, ranges):
        with c:
            if st.button(r, key=f"range_{r}", width="stretch",
                         type="primary" if r == range_label else "secondary"):
                st.session_state["price_range"] = r
                st.rerun()

    if hist_df is None or hist_df.empty:
        st.markdown(_html("<div class='mm-card'>No price data available.</div>"), unsafe_allow_html=True)
        return

    line_color = "#111111"
    up = hist_df["Close"].iloc[-1] >= hist_df["Close"].iloc[0]
    line_color = "#1a8a4a" if up else "#c0392b"

    y_min = float(hist_df["Close"].min())
    y_max = float(hist_df["Close"].max())
    span = y_max - y_min
    # Guard against a near-flat series (e.g. a very quiet 1D session) so the
    # padding never collapses to zero and the chart still shows a visible band.
    if span < y_max * 0.002:
        span = y_max * 0.01
    padding = span * 0.18
    y_range = [y_min - padding, y_max + padding]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=hist_df["Date"], y=hist_df["Close"],
        mode="lines", line=dict(color=line_color, width=2),
        fill="tozeroy", fillcolor=_hex_to_rgba(line_color, 0.08),
        hovertemplate="%{x|%b %d, %Y}<br>$%{y:.2f}<extra></extra>",
    ))
    fig.update_layout(
        height=340,
        margin=dict(l=0, r=0, t=10, b=0),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Inter", size=12, color="#6b7280"),
        xaxis=dict(showgrid=False, showline=False, zeroline=False),
        yaxis=dict(showgrid=True, gridcolor="#f2f2f2", showline=False, zeroline=False,
                    tickprefix="$", range=y_range, autorange=False),
        hovermode="x unified",
        showlegend=False,
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


# ----------------------------------------------------------------------
# News intelligence
# ----------------------------------------------------------------------

def render_news_section(news_items: list[dict]) -> None:
    render_section_title("News Intelligence")

    if not news_items:
        st.markdown(_html("<div class='mm-card'>No recent news found.</div>"), unsafe_allow_html=True)
        return

    rows = ""
    for item in news_items:
        color = sentiment_color(item["sentiment"])
        rows += f"""
        <div class="mm-news-item">
            <a class="mm-news-headline" href="{safe_link(item['link'])}" target="_blank" rel="noopener">{esc(item['headline'])}</a>
            <span class="mm-sentiment-badge" style="background:{color}1a; color:{color};">{item['sentiment']}</span>
            <div class="mm-news-meta">{esc(item['source'])} · {esc(item['date'])}</div>
        </div>
        """
    st.markdown(_html(f"<div class='mm-card'>{rows}</div>"), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# AI rating
# ----------------------------------------------------------------------

def render_score(result: dict) -> None:
    render_section_title("MarketMind Score")
    if result["score"] is None:
        st.markdown(_html(
            "<div class='mm-card'>There isn't enough company data to score this one. "
            "That's normal for funds and indexes.</div>"
        ), unsafe_allow_html=True)
        return

    fg, bg = {
        "Strong": ("#1a8a4a", "#eafaf0"),
        "Mixed": ("#80600a", "#fdf6e3"),
        "Weak": ("#c0392b", "#fdecea"),
    }[result["label"]]
    parts = "".join(
        f"<div class='mm-score-part'><span>{part['name']}</span><span>{esc(part['detail'])}</span>"
        f"<b style='color:{pct_change_color(part['points'] or None)}'>{part['points']:+d}</b></div>"
        for part in result["parts"]
    )
    st.markdown(_html(f"""
        <div class="mm-card">
            <div style="text-align:center; margin-bottom:14px;">
                <span class="mm-rating-badge" style="color:{fg}; background:{bg};">{result['label']}</span>
                <div class="mm-confidence"><strong>{result['score']}</strong> out of 100</div>
            </div>
            <div class="mm-score-part"><span>Starting point</span><span></span><b>50</b></div>
            {parts}
            <div class="mm-note">The score describes the company's current numbers. It hasn't been tested
            as a way to predict returns, and it isn't advice to buy or sell.</div>
        </div>
        """), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Financial health
# ----------------------------------------------------------------------

def render_financial_health(ratings: dict[str, float]) -> None:
    render_section_title("Financial Health")
    rows = ""
    for label, score in ratings.items():
        rows += f"""
        <div class="mm-stars-row">
            <span>{label}</span>
            <span class="mm-stars">{render_stars(score) if score is not None else "No data"}</span>
        </div>
        """
    st.markdown(_html(f"<div class='mm-card'>{rows}</div>"), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Investment thesis
# ----------------------------------------------------------------------

def render_investment_thesis(bull: list[str], bear: list[str], watch: list[str]) -> None:
    render_section_title("Bull and Bear Points")

    def card(title: str, items: list[str], empty: str) -> None:
        body = "".join(f"<li>{esc(i)}</li>" for i in items)
        body = f"<ul class='mm-thesis-list'>{body}</ul>" if items else f"<div class='mm-note'>{empty}</div>"
        st.markdown(_html(f"<div class='mm-card'><div class='mm-thesis-title'>{title}</div>{body}</div>"),
                    unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        card("Bull Case", bull, "None of the checks found a clear strength.")
    with c2:
        card("Bear Case", bear, "None of the checks found a clear weakness.")
    if watch:
        card("What to Watch", watch, "")


# ----------------------------------------------------------------------
# Competitor analysis
# ----------------------------------------------------------------------

def render_competitor_table(rows: list[dict]) -> None:
    render_section_title("Competitor Analysis")
    if not rows:
        st.markdown(_html("<div class='mm-card'>No competitor data available.</div>"), unsafe_allow_html=True)
        return

    import pandas as pd
    df = pd.DataFrame(rows)
    with st.container(border=True):
        st.dataframe(df, width="stretch", hide_index=True)


# ----------------------------------------------------------------------
# Explore page
# ----------------------------------------------------------------------

def render_explore_page(categories: dict[str, list[dict]]) -> None:
    render_section_title("Explore")
    tab_names = list(categories.keys())
    tabs = st.tabs(tab_names)
    for tab, name in zip(tabs, tab_names):
        with tab:
            rows = categories.get(name, [])
            if not rows:
                st.markdown(_html("<div class='mm-card'>No data available for this category right now.</div>"), unsafe_allow_html=True)
                continue
            for i in range(0, len(rows), 2):
                cols = st.columns(2)
                for col, row in zip(cols, rows[i:i + 2]):
                    with col:
                        color = pct_change_color(row["pct_change"])
                        arrow = "▲" if (row["pct_change"] or 0) >= 0 else "▼"
                        st.markdown(_html(f"""
                            <div class="mm-metric-card" style="margin-bottom:10px;">
                                <span style="font-weight:700; font-family:'IBM Plex Mono', monospace;">{row['ticker']}</span>
                                <span style="color:var(--mm-text-secondary); margin-left:6px; font-size:0.82rem;">{esc(row['name'])}</span>
                                <div style="margin-top:6px;">
                                    <span style="font-weight:600;">{format_currency(row['price'])}</span>
                                    <span style="color:{color}; font-weight:700; margin-left:8px;">{arrow} {format_percent(row['pct_change'])}</span>
                                </div>
                            </div>
                            """), unsafe_allow_html=True)
                        if st.button("View", key=f"explore_view_{name}_{row['ticker']}", width="stretch"):
                            st.session_state["experience"] = "research"  # company pages live there
                            st.session_state["ticker"] = row["ticker"]
                            st.session_state["page"] = "company"
                            st.session_state["price_range"] = "1Y"
                            st.rerun()


# ----------------------------------------------------------------------
# Portfolio analyzer
# ----------------------------------------------------------------------

def render_portfolio_summary(total_value: float, scores: dict, label: str = "Total Value") -> None:
    render_section_title("Portfolio Summary")
    cards = [
        (label, format_currency(total_value)),
        ("Diversification", f"{scores['diversification']}/100"),
        ("Largest Position", f"{scores['concentration']}%"),
        ("Market Sensitivity", f"{scores['risk']}/100"),
    ]
    html = "<div class='mm-metric-grid'>" + "".join(metric_card(l, v) for l, v in cards) + "</div>"
    st.markdown(_html(html), unsafe_allow_html=True)


def render_portfolio_help() -> None:
    st.caption("Market sensitivity is based on beta: 50 has moved with the market, and higher has swung more.")


def render_sector_allocation_chart(rows: list[dict]) -> None:
    render_section_title("Sector Allocation")
    sector_totals: dict[str, float] = {}
    for r in rows:
        sector_totals[r["sector"]] = sector_totals.get(r["sector"], 0) + r["market_value"]

    if not sector_totals:
        st.markdown(_html("<div class='mm-card'>No allocation data yet.</div>"), unsafe_allow_html=True)
        return

    palette = ["#111111", "#2563eb", "#6b7280", "#1a8a4a", "#c0392b",
               "#b8860b", "#8b5cf6", "#0ea5e9", "#f97316", "#14b8a6", "#94a3b8"]
    fig = go.Figure(data=[go.Pie(
        labels=list(sector_totals.keys()),
        values=list(sector_totals.values()),
        hole=0.55,
        marker=dict(colors=palette),
        textinfo="label+percent",
    )])
    fig.update_layout(
        height=360, margin=dict(l=0, r=0, t=10, b=0),
        showlegend=True, legend=dict(orientation="h", yanchor="bottom", y=-0.25),
        font=dict(family="Inter", size=12),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def render_largest_holdings(rows: list[dict], total_value: float) -> None:
    render_section_title("Largest Holdings")
    sorted_rows = sorted(rows, key=lambda r: r["market_value"], reverse=True)
    body = ""
    for r in sorted_rows:
        weight = (r["market_value"] / total_value) if total_value else 0
        body += f"""
        <div style="display:flex; align-items:center; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--mm-border);">
            <div>
                <span style="font-weight:700; font-family:'IBM Plex Mono', monospace;">{r['ticker']}</span>
                <span style="color:var(--mm-text-secondary); margin-left:8px; font-size:0.85rem;">{esc(r['name'])}</span>
            </div>
            <div style="text-align:right;">
                <span style="font-weight:600;">{format_currency(r['market_value'])}</span>
                <span style="color:var(--mm-text-secondary); margin-left:8px; font-size:0.85rem;">{weight*100:.1f}%</span>
            </div>
        </div>
        """
    st.markdown(_html(f"<div class='mm-card'>{body}</div>"), unsafe_allow_html=True)


def render_portfolio_insights(insights: list[str]) -> None:
    render_section_title("Portfolio Insights")
    lis = "".join(f"<li>{esc(i)}</li>" for i in insights)
    st.markdown(_html(f"<div class='mm-card'><ul class='mm-thesis-list'>{lis}</ul></div>"), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Learn: authentication
# ----------------------------------------------------------------------

def render_auth_page() -> None:
    import auth

    st.markdown(_html("""
        <div class="mm-rainbow-border" style="max-width:520px; margin:0 auto 16px auto;">
            <div class="mm-rainbow-border-inner" style="text-align:center;">
                <div class="mm-logo" style="font-size:2rem;">MarketMind Learn</div>
                <div class="mm-subtitle" style="margin-bottom:0;">Short lessons and $5,000 in virtual cash</div>
            </div>
        </div>
        """), unsafe_allow_html=True)

    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        if st.button("Start as a guest", key="guest_start", width="stretch", type="primary"):
            auth.continue_as_guest()
            st.rerun()
        st.caption(
            "Guest progress lasts until you refresh. An account lets you log back in, but this is a "
            "demo server and accounts can reset. Don't reuse a password from another site."
        )

        tab_login, tab_signup = st.tabs(["Log In", "Sign Up"])
        with tab_login:
            with st.form("login_form"):
                identifier = st.text_input("Username or email")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Log In", width="stretch")
            if submitted:
                success, message = auth.log_in(identifier, password)
                if success:
                    st.rerun()
                st.error(message)

        with tab_signup:
            with st.form("signup_form"):
                new_username = st.text_input("Username")
                new_email = st.text_input("Email")
                new_password = st.text_input("Password", type="password")
                confirm_password = st.text_input("Confirm password", type="password")
                submitted = st.form_submit_button("Create Account", width="stretch")
            if submitted:
                if new_password != confirm_password:
                    st.error("Passwords don't match.")
                else:
                    success, message = auth.sign_up(new_username, new_email, new_password)
                    if success:
                        auth.log_in(new_username, new_password)
                        st.rerun()
                    st.error(message)


def render_badges(badges: list[dict]) -> None:
    html = "".join(
        f"<div class='mm-badge {'' if b['earned'] else 'mm-badge-locked'}'>"
        f"<b><span class='mm-badge-icon'>{b['icon']}</span> {b['name']}</b>"
        f"<span>{'Earned' if b['earned'] else b['how']}</span></div>"
        for b in badges
    )
    st.markdown(_html(f"<div class='mm-badges'>{html}</div>"), unsafe_allow_html=True)


def render_lessons(completed: set[str], on_complete) -> None:
    """on_complete(lesson_id) saves progress, so this file never touches the database."""
    done = sum(lesson["id"] in completed for lesson in LESSONS)
    st.progress(done / len(LESSONS), text=f"{done} of {len(LESSONS)} lessons passed")

    for number, lesson in enumerate(LESSONS, 1):
        passed = lesson["id"] in completed
        with st.expander(f"{'✅' if passed else number} {lesson['title']}"):
            paragraphs = "".join(f"<p>{esc(p)}</p>" for p in lesson["body"])
            st.markdown(_html(f"""
                <div class="mm-lesson">{paragraphs}
                    <div class="mm-lesson-example"><strong>Example.</strong> {esc(lesson['example'])}</div>
                </div>
                """), unsafe_allow_html=True)
            with st.form(f"quiz_{lesson['id']}"):
                # Streamlit reads $...$ in a label as math, so escape it.
                choice = st.radio(lesson["question"].replace("$", "\\$"), lesson["options"], index=None)
                submitted = st.form_submit_button("Check answer")
            if submitted and choice is None:
                st.warning("Pick an answer first.")
            elif submitted and is_correct(lesson, choice):
                on_complete(lesson["id"])
                st.success(f"Correct. {lesson['why']}")
            elif submitted:
                st.error("Not quite. Look at the example again and have another go.")


def render_disclaimer_gate() -> None:
    st.markdown(_html("<div class='mm-section-title'>Before you start</div>"), unsafe_allow_html=True)
    st.markdown(_html("""
        <div class="mm-card">
            This simulator is for educational purposes only. It does not provide financial or
            investment advice. Simulated performance does not guarantee future real-world returns.
            MarketMind AI is not responsible for any financial decisions made based on information
            from this platform.
        </div>
        """), unsafe_allow_html=True)

    accepted = st.checkbox("I understand this is a simulation and not financial advice.")
    if st.button("Continue", type="primary", disabled=not accepted):
        import auth
        import database as db
        user = auth.current_user()
        db.accept_disclaimer(user["id"])
        st.session_state["auth_user"]["disclaimer_accepted"] = True
        st.rerun()


# ----------------------------------------------------------------------
# Learn: virtual portfolio dashboard
# ----------------------------------------------------------------------

def render_academy_header(username: str, cash_balance: float, total_value: float) -> None:
    render_section_title("Your Virtual Portfolio" if username.startswith("guest_") else f"{username}'s Virtual Portfolio")
    cards = [
        ("Total Account Value", format_currency(total_value)),
        ("Cash Balance", format_currency(cash_balance)),
        ("Invested Value", format_currency(total_value - cash_balance)),
    ]
    html = "<div class='mm-metric-grid'>" + "".join(metric_card(l, v) for l, v in cards) + "</div>"
    st.markdown(_html(html), unsafe_allow_html=True)


def render_trade_form() -> tuple[str, str, float, bool]:
    """Renders the buy/sell form. Returns (action, ticker, shares, submitted) —
    app.py owns actually executing the trade, since that's a consequential
    side effect (moving virtual cash) that belongs outside the UI layer."""
    render_section_title("Place a Trade")
    with st.form("trade_form", clear_on_submit=True):
        c1, c2, c3 = st.columns([2, 2, 1])
        with c1:
            ticker = st.text_input("Ticker", placeholder="e.g. AAPL")
        with c2:
            shares = st.number_input("Shares", min_value=0.0, step=1.0)
        with c3:
            action = st.selectbox("Action", ["Buy", "Sell"])
        submitted = st.form_submit_button("Submit Trade", width="stretch", type="primary")
    return action.upper(), ticker.strip().upper(), shares, submitted


def render_holdings_table(rows: list[dict]) -> None:
    render_section_title("Your Holdings")
    if not rows:
        st.markdown(_html("<div class='mm-card'>You don't own any positions yet — place your first trade above.</div>"), unsafe_allow_html=True)
        return

    body = ""
    for r in rows:
        pl = r["unrealized_pl"]
        color = pct_change_color(pl)
        arrow = "▲" if pl >= 0 else "▼"
        body += f"""
        <div style="display:flex; align-items:center; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--mm-border);">
            <div>
                <span style="font-weight:700; font-family:'IBM Plex Mono', monospace;">{r['ticker']}</span>
                <span style="color:var(--mm-text-secondary); margin-left:8px; font-size:0.85rem;">{r['shares']:g} shares, average cost {format_currency(r['avg_price'])}{"" if r["price"] is not None else " (price unavailable, shown at cost)"}</span>
            </div>
            <div style="text-align:right;">
                <span style="font-weight:600;">{format_currency(r['market_value'])}</span>
                <span style="color:{color}; font-weight:700; margin-left:8px;">{arrow} {format_currency(abs(pl))}</span>
            </div>
        </div>
        """
    st.markdown(_html(f"<div class='mm-card'>{body}</div>"), unsafe_allow_html=True)


def render_trade_history(trades: list[dict]) -> None:
    render_section_title("Trade History")
    if not trades:
        st.markdown(_html("<div class='mm-card'>No trades yet.</div>"), unsafe_allow_html=True)
        return

    import pandas as pd
    df = pd.DataFrame([{
        "Date": t["timestamp"][:19].replace("T", " "),
        "Ticker": t["ticker"],
        "Action": t["action"],
        "Shares": t["shares"],
        "Price": t["price"],
        "Realized P/L": t["realized_pl"] if t["realized_pl"] is not None else "—",
    } for t in trades])
    with st.container(border=True):
        st.dataframe(df, width="stretch", hide_index=True)
