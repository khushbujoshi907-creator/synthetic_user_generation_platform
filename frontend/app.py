"""Application shell: navigation, theming and workspace bootstrap."""

from __future__ import annotations

from html import escape
from pathlib import Path

import streamlit as st

from frontend import (
    analytics,
    behaviour,
    dashboard,
    feature_testing,
    insights_page,
    interviews,
    memory,
    ml_studio,
    multi_agent,
    personas,
    persona_studio,
    psychology,
    reports,
    research_lab,
    settings,
    synthetic_users,
    user_journey,
)
from frontend.components import theme
from frontend.state import init_state
from frontend.styles import get_css
from modules import llm

ASSETS = Path(__file__).resolve().parent / "assets"


def _s(key: str):
    return st.session_state[key]


# Each page is a small adapter that pulls the data it needs from session state.
def _dashboard():
    dashboard.render(_s("users"), _s("activities"), _s("interviews"), _s("journeys"), _s("multi_agent_runs"))


def _synthetic_users():
    synthetic_users.render()


def _personas():
    personas.render(_s("users"))


def _persona_studio():
    persona_studio.render(_s("users"))


def _behaviour():
    behaviour.render(_s("users"))


def _psychology():
    psychology.render(_s("users"))


def _interviews():
    interviews.render(_s("users"), _s("interviews"), _s("activities"))


def _memory():
    memory.render(_s("users"))


def _product_testing():
    feature_testing.render(_s("users"), _s("activities"))


def _research_lab():
    research_lab.render(_s("users"))


def _journeys():
    user_journey.render(_s("users"), _s("journeys"), _s("activities"))


def _multi_agent():
    multi_agent.render(_s("users"), _s("multi_agent_runs"), _s("activities"))


def _ml_studio():
    ml_studio.render(_s("users"))


def _insights():
    insights_page.render()


def _analytics():
    analytics.render(_s("users"), _s("interviews"), _s("journeys"), _s("multi_agent_runs"))


def _reports():
    reports.render(_s("users"), _s("interviews"), _s("journeys"), _s("multi_agent_runs"))


def _settings():
    settings.render()


PAGES = {
    "Workspace": [
        st.Page(_dashboard, title="Dashboard", icon=":material/space_dashboard:", url_path="dashboard", default=True),
        st.Page(_synthetic_users, title="Synthetic Users", icon=":material/group_add:", url_path="users"),
        st.Page(_persona_studio, title="Persona Studio", icon=":material/auto_awesome:", url_path="persona-studio"),
        st.Page(_personas, title="Persona Directory", icon=":material/badge:", url_path="personas"),
    ],
    "Understand": [
        st.Page(_behaviour, title="Behaviour Analysis", icon=":material/insights:", url_path="behaviour"),
        st.Page(_psychology, title="Psychological Profiling", icon=":material/psychology:", url_path="psychology"),
        st.Page(_interviews, title="AI Interviews", icon=":material/forum:", url_path="interviews"),
        st.Page(_memory, title="User Memory", icon=":material/history:", url_path="memory"),
    ],
    "Experiment": [
        st.Page(_product_testing, title="Product Testing", icon=":material/fact_check:", url_path="product-testing"),
        st.Page(_research_lab, title="Research Lab", icon=":material/science:", url_path="research-lab"),
        st.Page(_journeys, title="Journey Simulation", icon=":material/route:", url_path="journeys"),
        st.Page(_multi_agent, title="Multi-Agent Lab", icon=":material/hub:", url_path="multi-agent"),
    ],
    "Intelligence": [
        st.Page(_ml_studio, title="ML Studio", icon=":material/model_training:", url_path="ml-studio"),
        st.Page(_insights, title="Insights & Actions", icon=":material/lightbulb:", url_path="insights"),
        st.Page(_analytics, title="Research Analytics", icon=":material/monitoring:", url_path="analytics"),
    ],
    "Deliver": [
        st.Page(_reports, title="Reports", icon=":material/description:", url_path="reports"),
        st.Page(_settings, title="Settings", icon=":material/settings:", url_path="settings"),
    ],
}


def _sidebar_footer() -> None:
    users = len(st.session_state["users"])
    status = llm.status()
    engine = "Claude + rules" if status["active"] else "Rule-based engine"
    with st.sidebar:
        st.markdown("---")
        st.markdown(
            f'<div class="kv"><span>Synthetic users</span><strong>{users:,}</strong></div>'
            f'<div class="kv"><span>Response engine</span><strong>{escape(engine)}</strong></div>'
            f'<div class="kv"><span>Storage</span><strong>SQLite (persistent)</strong></div>',
            unsafe_allow_html=True,
        )
        st.caption("Theme: ⋮ menu → Settings → Light / Dark")


def render_app() -> None:
    st.set_page_config(
        page_title="Synthetic User Research Platform",
        page_icon=str(ASSETS / "persona-mark.svg"),
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(get_css(theme()), unsafe_allow_html=True)
    init_state()
    st.logo(str(ASSETS / "logo-wide.svg"), size="large", icon_image=str(ASSETS / "persona-mark.svg"))
    page = st.navigation(PAGES, position="sidebar")
    page.run()
    # Drawn after the page so counts and engine status include what the page just did
    # (e.g. users generated on this run, or Claude being paused after an error).
    _sidebar_footer()
