"""Reusable UI components for the design system."""

from __future__ import annotations

from html import escape
from typing import Any, Iterable

import streamlit as st

# Validated categorical order (violet, orange, blue, green, magenta, yellow,
# aqua, red): passes CVD and normal-vision separation in both modes.
PALETTE = {
    "light": ["#6a4ce2", "#f47230", "#257de0", "#008a17", "#ee7fac", "#f2a600", "#00b894", "#ec4647"],
    "dark": ["#9887ef", "#e76624", "#338ced", "#0aac23", "#e24d8b", "#d28e05", "#00a888", "#eb6263"],
}
SEQUENTIAL = {
    "light": ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"],
    "dark": ["#0e3d7e", "#1757ac", "#257de0", "#519ced", "#9dc8f7"],
}
DIVERGING = {
    "light": [[0, "#ec4647"], [0.5, "#efefef"], [1, "#257de0"]],
    "dark": [[0, "#eb6263"], [0.5, "#383838"], [1, "#338ced"]],
}
CHART_COLORS = PALETTE["light"]  # backward-compatible constant

ICONS = {
    "users": '<path d="M16 20v-1.5a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4V20"/><circle cx="9" cy="7" r="4"/><path d="M20 20v-1.5a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    "spark": '<path d="M12 3l1.9 5.6L19.5 10.5 13.9 12.4 12 18l-1.9-5.6L4.5 10.5l5.6-1.9z"/><path d="M19 3v4M17 5h4"/>',
    "chat": '<path d="M21 11.5a8.4 8.4 0 0 1-9 8.5 8.6 8.6 0 0 1-3.8-.9L3 21l1.9-5.7A8.5 8.5 0 1 1 21 11.5z"/>',
    "star": '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z"/>',
    "flow": '<path d="M4 19V5m0 14h16"/><path d="m7 15 4-4 3 2 6-7"/><path d="M16 6h4v4"/>',
    "brain": '<path d="M9.5 3a3.5 3.5 0 0 0-3.4 4.3A3.5 3.5 0 0 0 4 13.5 3.5 3.5 0 0 0 7.5 19H9V3.5"/><path d="M14.5 3a3.5 3.5 0 0 1 3.4 4.3 3.5 3.5 0 0 1 2.1 6.2A3.5 3.5 0 0 1 16.5 19H15V3.5"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "funnel": '<path d="M3 4h18l-7 8v6l-4 2v-8z"/>',
    "agents": '<circle cx="6" cy="7" r="3"/><circle cx="18" cy="7" r="3"/><circle cx="12" cy="17" r="3"/><path d="M8.5 8.5 11 15M15.5 8.5 13 15M9 7h6"/>',
    "bulb": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "alert": '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
    "trend": '<path d="m3 17 6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "db": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "price": '<path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "report": '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/>',
}

_INSIGHT_ICON = {"opportunity": "trend", "risk": "alert", "info": "info"}

BADGES = {
    "simulated": ("badge-sim", "Rule-based simulation"),
    "ml": ("badge-ml", "Trained ML model"),
    "llm": ("badge-llm", "Claude LLM"),
    "stat": ("badge-stat", "Statistical analysis"),
    "data": ("badge-neutral", "Workspace data"),
}


def theme() -> str:
    try:
        kind = st.context.theme.type
    except Exception:  # noqa: BLE001 - older runtimes / bare mode
        kind = None
    return "dark" if kind == "dark" else "light"


def colors() -> list[str]:
    return PALETTE[theme()]


def icon(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS.get(name, ICONS["spark"])}</svg>'


def badge(kind: str, label: str | None = None) -> str:
    css, default = BADGES.get(kind, BADGES["data"])
    return f'<span class="badge {css}">{escape(label or default)}</span>'


def page_header(title: str, description: str, eyebrow: str = "Synthetic User Research Platform",
                badges: Iterable[str] = ()) -> None:
    badge_html = "".join(badge(kind) for kind in badges)
    st.markdown(
        f'<div class="hero"><div class="hero-eyebrow"><span class="dot"></span>{escape(eyebrow)}</div>'
        f'<h1 class="hero-title">{escape(title)}</h1>'
        f'<div class="hero-desc">{escape(description)}</div>'
        f'{f"<div class=hero-badges>{badge_html}</div>" if badge_html else ""}</div>',
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str, icon_name: str = "spark", note: str = "") -> None:
    st.markdown(
        f'<div class="kpi"><div class="kpi-head"><span>{escape(label)}</span>'
        f'<span class="kpi-icon">{icon(icon_name)}</span></div>'
        f'<div class="kpi-value">{escape(str(value))}</div>'
        f'<div class="kpi-note">{escape(note)}</div></div>',
        unsafe_allow_html=True,
    )


def kpi_row(metrics: list[tuple[str, str, str, str]]) -> None:
    """metrics: (label, value, icon, note)."""
    for column, metric in zip(st.columns(len(metrics)), metrics):
        with column:
            metric_card(*metric)


def section_title(title: str, caption: str | None = None) -> None:
    st.subheader(title)
    if caption:
        st.caption(caption)


def notice(message: str, kind: str = "simulated") -> None:
    st.markdown(f'<div class="notice">{badge(kind)} {escape(message)}</div>', unsafe_allow_html=True)


def demo_notice(message: str = "Generated profiles are synthetic users, not real customer data.") -> None:
    notice(message, "simulated")


def empty_state(title: str, body: str, icon_name: str = "spark") -> None:
    st.markdown(
        f'<div class="empty"><div class="empty-icon">{icon(icon_name)}</div>'
        f'<strong>{escape(title)}</strong><p>{escape(body)}</p></div>',
        unsafe_allow_html=True,
    )


def insight_card(item: dict[str, Any]) -> None:
    kind = item.get("type", "info")
    st.markdown(
        f'<div class="insight {escape(kind)}"><div class="insight-icon">{icon(_INSIGHT_ICON.get(kind, "info"))}</div>'
        f'<div><div class="insight-title">{escape(item["title"])}</div>'
        f'<div class="insight-detail">{escape(item["detail"])}</div>'
        f'<div class="insight-reco"><b>Recommendation ·</b> {escape(item["recommendation"])}</div>'
        f'<div class="insight-meta">{badge("data", item["source"])}'
        f'<span class="badge badge-neutral">{escape(item["metric"])}</span></div></div></div>',
        unsafe_allow_html=True,
    )


def meter(value: float) -> str:
    pct = max(0.0, min(1.0, float(value))) * 100
    return f'<div class="meter"><span style="width:{pct:.0f}%"></span></div>'


def style_plotly(figure, height: int | None = None):
    """Transparent, theme-aware Plotly styling with recessive grid."""
    mode = theme()
    grid = "rgba(140,135,170,0.18)" if mode == "light" else "rgba(150,145,190,0.16)"
    figure.update_layout(
        font=dict(family="Inter, sans-serif", size=12),
        colorway=PALETTE[mode],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend_title_text="",
        margin=dict(l=8, r=12, t=28, b=8),
        hoverlabel=dict(font_family="Inter, sans-serif"),
        bargap=0.28,
    )
    if height is not None:
        figure.update_layout(height=height)
    figure.update_xaxes(gridcolor=grid, zeroline=False, linecolor=grid)
    figure.update_yaxes(gridcolor=grid, zeroline=False, linecolor=grid)
    return figure


def chart(figure, height: int | None = None, key: str | None = None) -> None:
    st.plotly_chart(style_plotly(figure, height), width="stretch", key=key,
                    config={"displayModeBar": False})


def coming_soon(title: str, description: str) -> None:  # retained for compatibility
    empty_state(title, description)
