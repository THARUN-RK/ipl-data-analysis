"""Design system: CSS loader, team color helper, and shared Plotly theme."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import plotly.graph_objects as go
import streamlit as st

from src.config import ACCENT_COLOR, COLORBLIND_PALETTE, PRIMARY_COLOR, TEAM_COLORS

STYLES_PATH: Path = Path(__file__).resolve().parent / "styles.css"


def inject_custom_css() -> None:
    """Load dashboard/styles.css once per page render."""
    if STYLES_PATH.exists():
        css_text = STYLES_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css_text}</style>", unsafe_allow_html=True)


def get_team_color(team_name: str, fallback_idx: int = 0) -> str:
    """Return official franchise color or a color-blind-safe fallback."""
    if team_name in TEAM_COLORS:
        return TEAM_COLORS[team_name]
    return COLORBLIND_PALETTE[fallback_idx % len(COLORBLIND_PALETTE)]


def apply_ipl_plotly_theme(
    fig: go.Figure,
    title: Optional[str] = None,
    xaxis_title: Optional[str] = None,
    yaxis_title: Optional[str] = None,
    height: int = 440,
    show_legend: bool = True,
) -> go.Figure:
    """Apply the single shared IPL Plotly template (light/dark mode compatible)."""
    fig.update_layout(
        title={
            "text": title or "",
            "font": {"family": "Poppins, Inter, sans-serif", "size": 16},
            "x": 0.01,
            "xanchor": "left",
        }
        if title
        else None,
        font={"family": "Inter, sans-serif", "size": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=COLORBLIND_PALETTE,
        height=height,
        margin={"l": 48, "r": 24, "t": 52 if title else 24, "b": 48},
        showlegend=show_legend,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
            "bgcolor": "rgba(0,0,0,0)",
        },
        hovermode="closest",
        hoverlabel={
            "bgcolor": PRIMARY_COLOR,
            "font_size": 12,
            "font_family": "Inter, sans-serif",
            "font_color": "#FFFFFF",
            "bordercolor": ACCENT_COLOR,
        },
    )
    fig.update_xaxes(
        title_text=xaxis_title,
        showgrid=True,
        gridcolor="rgba(148, 163, 184, 0.22)",
        zeroline=False,
        automargin=True,
    )
    fig.update_yaxes(
        title_text=yaxis_title,
        showgrid=True,
        gridcolor="rgba(148, 163, 184, 0.22)",
        zeroline=False,
        automargin=True,
    )
    return fig
