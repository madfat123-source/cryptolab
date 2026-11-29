"""Obsidian design tokens and Plotly integration."""
from pathlib import Path

import streamlit as st

_NAMES = "background surface navigation border text muted accent selected on-accent positive negative warning".split()
_PALETTES = {
    "Dark": "#0B1017 #151D28 #101722 #293749 #E7EDF5 #A5B2C4 #69A7FA #20354E #101722 #42C5A0 #F27D87 #E8B75D",
    "Light": "#F5F7FA #FFFFFF #EDF1F6 #DCE3EB #172334 #526174 #245FC2 #E0EBFC #FFFFFF #087F64 #B42339 #956000",
}
PALETTES = {mode: dict(zip(_NAMES, colors.split())) for mode, colors in _PALETTES.items()}


def apply_theme(mode: str, collapsed: bool, css: str) -> dict:
    tokens = PALETTES[mode]
    declarations = ";".join(f"--oq-{name}:{color}" for name, color in tokens.items())
    sidebar = 56 if collapsed else 208
    scheme = "dark" if mode == "Dark" else "light"
    st.html(f"<style>:root{{{declarations};--oq-sidebar:{sidebar}px;color-scheme:{scheme}}}{css}</style>")
    return tokens


def plot_style(fig, tokens, *, height=None):
    """Apply the same palette used by the application shell."""
    fig.update_layout(
        template="plotly_dark" if tokens["background"] == PALETTES["Dark"]["background"] else "plotly_white",
        paper_bgcolor=tokens["surface"], plot_bgcolor=tokens["background"],
        font=dict(family="system-ui, Segoe UI, Arial, sans-serif", color=tokens["text"], size=12),
        colorway=[tokens[key] for key in ("accent", "positive", "warning", "negative", "muted")],
        margin=dict(l=10, r=12, t=30, b=18),
        height=height,
    )
    fig.update_xaxes(gridcolor=tokens["border"], zeroline=False)
    fig.update_yaxes(gridcolor=tokens["border"], zeroline=False)
    return fig


CSS = Path(__file__).with_name("obsidian.css").read_text(encoding="utf-8-sig")
FOCUS_SCRIPT = Path(__file__).with_name("focus.js").read_text(encoding="utf-8")


def setup_focus():
    """Restore focus to the help trigger when Streamlit closes its drawer."""
    st.html(f"<script>{FOCUS_SCRIPT}</script>", unsafe_allow_javascript=True)
