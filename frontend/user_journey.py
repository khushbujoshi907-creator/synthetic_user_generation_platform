from __future__ import annotations

from datetime import datetime, timezone
from html import escape

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.components import chart, colors, empty_state, kpi_row, notice, page_header, section_title, theme
from frontend.data import user_label
from frontend.state import add_artifact, log_activity
from modules.journey_engine import PRICE_LEVELS, Scenario, compare_scenarios, run_funnel, step_probability
from modules.module7 import simulate_journey


def _estimate_budget(income_range: str) -> str:
    return "Low" if income_range == "Below 15000" else "Standard"


def _scenario_inputs(prefix: str, name: str, defaults: dict) -> Scenario:
    scenario_name = st.text_input("Scenario name", name, key=f"{prefix}_name", max_chars=40)
    price = st.select_slider("Price level", list(PRICE_LEVELS), value=defaults.get("price", "Mid-range"), key=f"{prefix}_price")
    friction = st.slider("UX friction", 0.0, 1.0, defaults.get("friction", 0.3), 0.05, key=f"{prefix}_friction",
                         help="0 = effortless experience, 1 = painful experience")
    c1, c2, c3 = st.columns(3)
    trust = c1.checkbox("Trust signals", defaults.get("trust", True), key=f"{prefix}_trust")
    discount = c2.checkbox("Discount offer", defaults.get("discount", False), key=f"{prefix}_discount")
    guest = c3.checkbox("Guest checkout", defaults.get("guest", True), key=f"{prefix}_guest")
    return Scenario(scenario_name or name, price, friction, trust, discount, guest)


def _core_steps(result: dict) -> pd.DataFrame:
    """Funnel stages every session passes through; optional steps would make the funnel widen again."""
    funnel = pd.DataFrame(result["funnel"])
    if "optional" in funnel:
        funnel = funnel[~funnel["optional"].astype(bool)]
    return funnel


def _funnel_figure(result: dict, name: str | None = None, color: str | None = None):
    funnel = _core_steps(result)
    ink = "#14112a" if theme() == "dark" else "#ffffff"
    return go.Funnel(y=funnel["step"], x=funnel["entered"], name=name or result["scenario"]["name"],
                     textinfo="value+percent initial", marker=dict(color=color or colors()[0]),
                     textfont=dict(color=ink), connector=dict(line=dict(width=0)))


def _single_tab(users: list[dict], journeys: list[dict]) -> None:
    notice("Module 7 sequence with per-step continuation probabilities from the journey engine.", "simulated")
    by_id = {u["user_id"]: u for u in users}
    with st.form("journey_form"):
        user_id = st.selectbox("Synthetic persona", list(by_id), format_func=lambda i: user_label(by_id[i]))
        budget_scenario = st.selectbox("Budget scenario", ["Infer from income", "Low", "Standard"])
        submitted = st.form_submit_button("Simulate journey", type="primary")
    if submitted:
        persona = by_id[user_id]
        budget = _estimate_budget(str(persona.get("income_range", ""))) if budget_scenario == "Infer from income" else budget_scenario
        steps = simulate_journey({**persona, "budget": budget})
        probabilities = [round(step_probability(step, persona, Scenario()), 3) for step in steps]
        run = {"user_id": user_id, "user_name": persona.get("name", "Synthetic user"), "budget": budget,
               "steps": steps, "step_probabilities": probabilities, "created_at": datetime.now(timezone.utc).isoformat()}
        add_artifact("journeys", run)
        log_activity(f"Simulated a {len(steps)}-step user journey", f"{run['user_name']} · {budget} budget")
    if not journeys:
        st.caption("Your first journey will be shown here.")
        return
    latest = journeys[-1]
    section_title(f"Journey flow · {latest['user_name']}", f"Budget scenario: {latest['budget']}")
    probabilities = latest.get("step_probabilities") or [None] * len(latest["steps"])
    cumulative = 1.0
    for start in range(0, len(latest["steps"]), 4):
        for column, (index, step) in zip(st.columns(4), list(enumerate(latest["steps"]))[start:start + 4]):
            p = probabilities[index]
            if p is not None:
                cumulative *= p
            detail = f"Continue {p:.0%} · reach {cumulative:.0%}" if p is not None else ""
            column.markdown(f'<div class="step"><div class="step-n">Step {index + 1:02d}</div>'
                            f'<div class="step-t">{escape(step)}</div><div class="step-p">{detail}</div></div>',
                            unsafe_allow_html=True)
    with st.expander("Journey history"):
        st.dataframe(pd.DataFrame([{"Persona": j["user_name"], "Budget": j["budget"], "Steps": " → ".join(j["steps"]),
                                    "Simulated at": j["created_at"]} for j in reversed(journeys[-30:])]),
                     width="stretch", hide_index=True)


def _funnel_tab(users: list[dict]) -> None:
    notice("Monte-Carlo simulation: every user walks their journey many times; each step continues with a "
           "probability driven by their traits and the scenario.", "simulated")
    left, right = st.columns([1, 1.6])
    with left, st.container(border=True):
        scenario = _scenario_inputs("f", "Baseline", {})
        sessions = st.select_slider("Sessions per user", [50, 100, 200, 500, 1000], value=200)
        run = st.button("Run funnel simulation", type="primary", key="run_funnel")
    if run:
        with st.spinner("Simulating sessions…"):
            result = run_funnel(users, scenario, sessions, seed=7)
        add_artifact("funnel_runs", {"result": result, "scenario_name": scenario.name})
        log_activity("Ran funnel simulation", f"{scenario.name} · {result['conversion_rate']:.1%} conversion over {result['total_sessions']:,} sessions")
    runs = st.session_state["funnel_runs"]
    with right:
        if not runs:
            empty_state("No funnel yet", "Configure a scenario and run the simulation.", "funnel")
            return
        result = runs[-1]["result"]
        kpi_row([
            ("Conversion rate", f"{result['conversion_rate']:.1%}", "target", f"{result['total_sessions']:,} sessions"),
            ("Biggest drop-off", result["biggest_drop_off"] or "—", "alert", "Predicted friction hotspot"),
            ("Participants", f"{result['participants']}", "users", result["scenario"]["name"]),
        ])
        figure = go.Figure(_funnel_figure(result))
        figure.update_layout(showlegend=False)
        chart(figure, 360, key="funnel_main")
        optional = [row["step"] for row in result["funnel"] if row.get("optional")]
        if optional:
            st.caption(f"Optional step{'s' if len(optional) > 1 else ''} not shown in the funnel: "
                       f"{', '.join(optional)} (only some journeys include it; see drop-off rates below).")
    funnel = pd.DataFrame(result["funnel"])
    if "optional" in funnel:
        funnel["step"] = [f"{step} (optional)" if flag else step for step, flag in zip(funnel["step"], funnel["optional"])]
    a, b = st.columns(2)
    with a, st.container(border=True):
        section_title("Drop-off rate by step", "Share of sessions reaching a step that abandon it")
        figure = px.bar(funnel, x="step", y="drop_off_rate", text=funnel["drop_off_rate"].map(lambda v: f"{v:.0%}"),
                        color_discrete_sequence=colors()[1:2])
        figure.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False)
        figure.update_layout(yaxis=dict(tickformat=".0%", title=None), xaxis_title=None)
        chart(figure, 300, key="dropoff")
    with b, st.container(border=True):
        section_title("Conversion by segment")
        segments = pd.DataFrame(result["per_segment"].items(), columns=["Segment", "Conversion"]).sort_values("Conversion")
        figure = px.bar(segments, x="Conversion", y="Segment", orientation="h", text=segments["Conversion"].map(lambda v: f"{v:.0%}"),
                        color_discrete_sequence=colors()[:1])
        figure.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False)
        figure.update_layout(xaxis=dict(tickformat=".0%", range=[0, max(0.1, segments["Conversion"].max() * 1.25)]), yaxis_title=None)
        chart(figure, 300, key="seg_conv")
    with st.expander("Per-user conversion (lowest first)"):
        st.dataframe(pd.DataFrame(result["per_user"]), width="stretch", hide_index=True)


def _whatif_tab(users: list[dict]) -> None:
    notice("Both scenarios run on the same users with the same random numbers, so the difference is the scenario effect.", "simulated")
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown("**Scenario A**")
        a = _scenario_inputs("wa", "Current experience", {"friction": 0.5, "trust": False})
    with right, st.container(border=True):
        st.markdown("**Scenario B**")
        b = _scenario_inputs("wb", "Improved experience", {"friction": 0.2, "trust": True, "discount": True})
    if st.button("Compare scenarios", type="primary", key="run_whatif"):
        with st.spinner("Simulating both scenarios…"):
            comparison = compare_scenarios(users, a, b, 200, seed=11)
        st.session_state["latest_whatif"] = comparison
        add_artifact("funnel_runs", {"result": comparison["b"], "scenario_name": b.name, "comparison_with": a.name})
        log_activity("Compared journey scenarios", f"{a.name} vs {b.name} · lift {comparison['absolute_lift']:+.1%}")
    comparison = st.session_state.get("latest_whatif")
    if not comparison:
        return
    rel = comparison["relative_lift"]
    kpi_row([
        (comparison["a"]["scenario"]["name"], f"{comparison['a']['conversion_rate']:.1%}", "funnel", "Conversion"),
        (comparison["b"]["scenario"]["name"], f"{comparison['b']['conversion_rate']:.1%}", "funnel", "Conversion"),
        ("Absolute lift", f"{comparison['absolute_lift']:+.1%}", "trend", f"Relative {rel:+.0%}" if rel is not None else ""),
        ("Better scenario", comparison["winner"], "target", "Higher simulated conversion"),
    ])
    palette = colors()
    figure = go.Figure([_funnel_figure(comparison["a"], color=palette[0]), _funnel_figure(comparison["b"], color=palette[1])])
    figure.update_layout(legend=dict(orientation="h", y=-0.1))
    chart(figure, 420, key="whatif_funnel")


def render(users: list[dict], journeys: list[dict], activities: list[dict]) -> None:
    page_header(
        "Journey Simulation",
        "Simulate shopping journeys, predict where each segment drops off, and test what-if scenarios "
        "such as lower friction, trust signals or discounts before building them.",
        eyebrow="Experiment", badges=("simulated",),
    )
    if not users:
        empty_state("No users", "Generate synthetic users before simulating journeys.", "flow")
        return
    funnel_tab, whatif_tab, single_tab = st.tabs(["Funnel simulation", "What-if comparison", "Single journey"])
    with funnel_tab:
        _funnel_tab(users)
    with whatif_tab:
        _whatif_tab(users)
    with single_tab:
        _single_tab(users, journeys)
