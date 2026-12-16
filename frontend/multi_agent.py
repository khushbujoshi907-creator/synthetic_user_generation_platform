from __future__ import annotations

from datetime import datetime, timezone
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend.components import badge, chart, colors, empty_state, kpi_row, notice, page_header, section_title
from frontend.data import user_label
from frontend.state import add_artifact, add_artifacts, log_activity
from modules import llm
from modules.focus_group import run_focus_group
from modules.journey_engine import PRICE_LEVELS
from modules.module6 import DEFAULT_FEATURES
from modules.module8 import AGENT_SPEC, run_multi_agent_interaction


def _focus_group_tab(users: list[dict]) -> None:
    notice("Participant agents debate a concept. Stances update each round by trait-weighted social influence "
           "(agreeable agents are more persuadable; extraverts are more influential).", "simulated")
    by_id = {u["user_id"]: u for u in users}
    with st.form("focus_group_form"):
        left, right = st.columns(2)
        with left:
            name = st.text_input("Concept name", "SmartCart Pro", max_chars=60)
            description = st.text_input("Description", "AI shopping assistant with fast delivery", max_chars=160)
            price = st.select_slider("Price level", list(PRICE_LEVELS), value="Mid-range")
            features = st.multiselect("Features", DEFAULT_FEATURES, default=["AI Recommendations", "Express Delivery", "Free Delivery"])
        with right:
            participants = st.multiselect("Participants (3–12)", list(by_id), default=list(by_id)[:6],
                                          format_func=lambda i: user_label(by_id[i]))
            rounds = st.slider("Discussion rounds", 1, 6, 3)
            narrate = st.toggle("Synthesizer narrative by Claude (when available)", value=llm.status()["active"])
        submitted = st.form_submit_button("Run focus group", type="primary")
    if submitted:
        try:
            with st.spinner("Agents are discussing…"):
                result = run_focus_group([by_id[i] for i in participants],
                                         {"name": name, "description": description, "price_level": price, "features": features},
                                         rounds=rounds, seed=None, narrate_with_llm=narrate)
        except ValueError as error:
            st.error(str(error))
        else:
            add_artifact("focus_groups", result)
            log_activity(f"Focus group on '{name}'",
                         f"{len(participants)} agents · {rounds} rounds · {result['summary']['adoption_intent']:.0%} adoption intent")
    groups = st.session_state["focus_groups"]
    if not groups:
        return
    result = groups[-1]
    summary = result["summary"]
    st.divider()
    section_title(f"Session · {result['concept']['name']}", result["method"])
    kpi_row([
        ("Adoption intent", f"{summary['adoption_intent']:.0%}", "target", "Final stance above +0.2"),
        ("Rejection", f"{summary['rejection_share']:.0%}", "alert", "Final stance below −0.2"),
        ("Consensus", f"{summary['consensus']:.0%}", "agents", f"Polarisation σ = {summary['polarization']:.2f}"),
        ("Opinion shift", f"{summary['average_opinion_shift']:.2f}", "trend", "Mean |final − initial| stance"),
    ])
    left, right = st.columns([1.3, 1])
    with left, st.container(border=True):
        section_title("Opinion dynamics", "Each line is one agent's stance per round (−1 reject … +1 adopt)")
        figure = go.Figure()
        palette = colors()
        for index, participant in enumerate(result["participants"]):
            figure.add_trace(go.Scatter(
                x=list(range(len(participant["trajectory"]))), y=participant["trajectory"], mode="lines+markers",
                name=participant["name"], line=dict(width=2, color=palette[index % len(palette)]), marker_size=8,
                hovertemplate=f"{participant['name']}<br>Round %{{x}}: %{{y:+.2f}}<extra></extra>"))
        figure.add_hrect(y0=-0.2, y1=0.2, fillcolor="gray", opacity=0.08, line_width=0)
        figure.update_layout(xaxis=dict(title="Round", dtick=1), yaxis=dict(range=[-1.05, 1.05], title="Stance"),
                             legend=dict(orientation="h", y=-0.2))
        chart(figure, 380, key="fg_dynamics")
    with right, st.container(border=True):
        section_title("Synthesizer summary", f"Source: {summary['narrative_source']}")
        st.markdown(badge("llm" if summary["narrative_source"] == "claude" else "simulated",
                          "Claude narrative" if summary["narrative_source"] == "claude" else "Template narrative"),
                    unsafe_allow_html=True)
        st.write(summary["narrative"])
        st.markdown("**Recommendations**")
        for item in summary["recommendations"]:
            st.markdown(f"- {item}")
        if summary["key_influencers"]:
            st.markdown("**Key influencers:** " + ", ".join(
                f"{i['name']} ({i['influence_credit']:.2f})" for i in summary["key_influencers"]))
    with st.expander("Full transcript", expanded=False):
        for line in result["transcript"]:
            moderator = line["role"] == "moderator"
            stance = "" if moderator else f'<span class="badge badge-neutral">stance {line["stance"]:+.2f} · {line["topic"]}</span>'
            st.markdown(f'<div class="bubble {"moderator" if moderator else ""}"><div class="bubble-who">'
                        f'R{line["round"]} · {escape(line["speaker"])} {stance}</div>'
                        f'<div class="bubble-text">{escape(line["text"])}</div></div>', unsafe_allow_html=True)
    st.dataframe(pd.DataFrame([{k: p[k] for k in ("name", "segment", "initial_stance", "final_stance", "primary_topic")}
                               for p in result["participants"]]), width="stretch", hide_index=True)


def _pipeline_tab(users: list[dict], runs: list[dict]) -> None:
    notice("Deterministic role pipeline (Module 8): Moderator → Persona Context → Participant → Analyst → Synthesizer.", "simulated")
    by_id = {u["user_id"]: u for u in users}
    for column, agent in zip(st.columns(len(AGENT_SPEC)), AGENT_SPEC):
        column.markdown(f'<div class="card"><span class="status-pill">{escape(agent["name"])}</span>'
                        f'<div class="small-muted" style="margin-top:10px">{escape(agent["responsibility"])}</div></div>',
                        unsafe_allow_html=True)
    st.write("")
    with st.form("multi_agent_form"):
        question = st.text_area("Research question", placeholder="What would make this experience easier to trust?", max_chars=500)
        audience = st.multiselect("Participants", list(by_id), default=list(by_id)[:3], format_func=lambda i: user_label(by_id[i]))
        submitted = st.form_submit_button("Run role pipeline", type="primary")
    if submitted:
        if not question.strip():
            st.error("Enter a research question.")
        elif not audience:
            st.error("Choose at least one participant.")
        else:
            new_runs = []
            for user_id in audience:
                result = run_multi_agent_interaction(by_id[user_id], question)
                result["created_at"] = datetime.now(timezone.utc).isoformat()
                new_runs.append(result)
            add_artifacts("multi_agent_runs", new_runs)
            log_activity(f"Completed {len(new_runs)} role-pipeline run(s)", question.strip()[:85])
    if not runs:
        return
    history = pd.DataFrame([{
        "Participant": r.get("user_name"), "Research question": r.get("research_question"),
        "Response": r.get("simulation_result", {}).get("answer"),
        "Confidence": r.get("simulation_result", {}).get("confidence_score"), "Created at": r.get("created_at"),
    } for r in runs])
    st.dataframe(history, width="stretch", hide_index=True)
    st.download_button("Export execution history", history.to_csv(index=False).encode("utf-8"),
                       "role_pipeline_history.csv", "text/csv")
    for run in reversed(runs[-5:]):
        with st.expander(f"{run['user_name']} · {run['research_question'][:70]}"):
            st.dataframe(pd.DataFrame(run["agent_activities"])[["agent", "activity", "output"]], width="stretch", hide_index=True)
            for insight in run["final_research_insights"]:
                st.markdown(f"- {insight}")


def render(users: list[dict], runs: list[dict], activities: list[dict]) -> None:
    page_header(
        "Multi-Agent Lab",
        "Simulate group dynamics with agent-based focus groups, or trace a single question through the "
        "documented role pipeline.",
        eyebrow="Experiment", badges=("simulated", "llm"),
    )
    if len(users) < 3:
        empty_state("Not enough users", "Generate at least 3 synthetic users to run multi-agent simulations.", "agents")
        return
    focus_tab, pipeline_tab = st.tabs(["Focus group (opinion dynamics)", "Role pipeline"])
    with focus_tab:
        _focus_group_tab(users)
    with pipeline_tab:
        _pipeline_tab(users, runs)
