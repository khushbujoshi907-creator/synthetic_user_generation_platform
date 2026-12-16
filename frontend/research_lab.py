from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.components import chart, colors, empty_state, kpi_row, notice, page_header, section_title
from frontend.data import user_label
from frontend.state import add_artifact, log_activity
from modules.journey_engine import PRICE_LEVELS
from modules.module6 import DEFAULT_FEATURES
from modules.research_lab import run_concept_test, run_pricing_study


def _concept_inputs(prefix: str, defaults: dict) -> dict:
    name = st.text_input("Concept name", defaults["name"], key=f"{prefix}_name", max_chars=60)
    description = st.text_input("One-line description", defaults["description"], key=f"{prefix}_desc", max_chars=160)
    price = st.selectbox("Price level", list(PRICE_LEVELS), index=list(PRICE_LEVELS).index(defaults["price"]), key=f"{prefix}_price")
    features = st.multiselect("Features", DEFAULT_FEATURES, default=defaults["features"], key=f"{prefix}_feat")
    extra = st.text_input("Extra features (comma-separated)", key=f"{prefix}_extra")
    features = features + [f.strip() for f in extra.split(",") if f.strip()]
    return {"name": name, "description": description, "price_level": price, "features": features}


def _audience(users: list[dict], key: str) -> list[dict]:
    by_id = {u["user_id"]: u for u in users}
    scope = st.radio("Audience", ["All users", "Choose a segment", "Choose users"], horizontal=True, key=f"{key}_scope")
    if scope == "Choose a segment":
        segments = sorted({str(u.get("customer_segment")) for u in users})
        segment = st.selectbox("Segment", segments, key=f"{key}_segment")
        return [u for u in users if str(u.get("customer_segment")) == segment]
    if scope == "Choose users":
        ids = st.multiselect("Participants", list(by_id), format_func=lambda i: user_label(by_id[i]), key=f"{key}_ids")
        return [by_id[i] for i in ids]
    return users


def _concept_tab(users: list[dict]) -> None:
    notice("Within-subject design: every participant rates both concepts; a paired t-test checks the difference.", "stat")
    audience = _audience(users, "ab")
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown("**Concept A**")
        concept_a = _concept_inputs("a", {"name": "Premium Plus", "description": "Premium membership with fast delivery",
                                          "price": "Premium", "features": ["Express Delivery", "Subscription Plans"]})
    with right, st.container(border=True):
        st.markdown("**Concept B**")
        concept_b = _concept_inputs("b", {"name": "Smart Saver", "description": "AI-curated deals with free delivery",
                                          "price": "Budget", "features": ["AI Recommendations", "Free Delivery"]})
    if st.button("Run concept test", type="primary", key="run_ab"):
        try:
            result = run_concept_test(audience, concept_a, concept_b)
        except ValueError as error:
            st.error(str(error))
        else:
            add_artifact("experiments", result)
            log_activity("Ran A/B concept test", f"{concept_a['name']} vs {concept_b['name']} · winner: {result['winner']}")
    experiments = st.session_state["experiments"]
    if not experiments:
        return
    result = experiments[-1]
    a, b = result["concept_a"]["name"], result["concept_b"]["name"]
    st.divider()
    section_title(f"Latest result · {a} vs {b}", result["method"])
    kpi_row([
        ("Winner", result["winner"], "target", "Significant at α = 0.05" if result["significant"] else "Difference not significant"),
        ("Mean appeal", f"{result['mean_a']:.1f} vs {result['mean_b']:.1f}", "star", f"{a} vs {b} (0–100)"),
        ("p-value", f"{result['p_value']:.2g}", "flow", f"t = {result['t_statistic']:.2f}, n = {result['participants']}"),
        ("Effect size", f"{result['cohens_dz']:+.2f}", "trend", f"Cohen's d_z · {result['effect_size']}"),
        ("95% CI of B−A", f"{result['ci95'][0]:+.1f} to {result['ci95'][1]:+.1f}", "info", f"{result['preference_share_b']:.0%} prefer {b}"),
    ])
    responses = pd.DataFrame(result["responses"])
    left, right = st.columns(2)
    palette = colors()
    with left, st.container(border=True):
        section_title("Appeal score distribution")
        long = responses.melt(id_vars=["user_name"], value_vars=["score_a", "score_b"], var_name="Concept", value_name="Appeal")
        long["Concept"] = long["Concept"].map({"score_a": a, "score_b": b})
        figure = px.box(long, x="Concept", y="Appeal", points="all", color="Concept",
                        color_discrete_map={a: palette[0], b: palette[1]}, hover_data=["user_name"])
        figure.update_layout(showlegend=False, xaxis_title=None, yaxis=dict(range=[0, 100]))
        chart(figure, 330, key="ab_box")
    with right, st.container(border=True):
        section_title("Preference by segment", f"Mean difference ({b} − {a})")
        segments = pd.DataFrame(result["segments"])
        figure = px.bar(segments, x="mean_difference", y="segment", orientation="h", text="mean_difference",
                        color_discrete_sequence=palette[2:3], hover_data=["participants"])
        figure.update_traces(marker_cornerradius=4, texttemplate="%{x:+.1f}", textposition="outside", cliponaxis=False)
        figure.add_vline(x=0, line_width=1, line_color="rgba(128,128,128,.6)")
        figure.update_layout(xaxis_title="Appeal points", yaxis_title=None)
        chart(figure, 330, key="ab_seg")
    with st.expander("Participant-level responses"):
        st.dataframe(responses, width="stretch", hide_index=True)


def _pricing_tab(users: list[dict]) -> None:
    notice("Van Westendorp Price Sensitivity Meter: each persona states four price thresholds derived from income, "
           "price sensitivity and concept appeal.", "stat")
    audience = _audience(users, "vw")
    left, right = st.columns([1, 2])
    with left:
        reference = st.number_input("Reference price (₹)", min_value=1.0, max_value=1_000_000.0, value=499.0, step=50.0)
        attach = st.checkbox("Condition on a concept", value=True)
    with right:
        concept = _concept_inputs("vw", {"name": "Smart Saver", "description": "", "price": "Mid-range",
                                         "features": ["AI Recommendations", "Free Delivery"]}) if attach else None
    if st.button("Run pricing study", type="primary", key="run_vw"):
        try:
            study = run_pricing_study(audience, reference, concept)
        except ValueError as error:
            st.error(str(error))
        else:
            add_artifact("pricing_studies", study)
            low, high = study["acceptable_range"]
            log_activity("Ran Van Westendorp pricing study", f"Acceptable range {low} – {high}" if low and high else "Completed")
    studies = st.session_state["pricing_studies"]
    if not studies:
        return
    study = studies[-1]
    points = study["price_points"]
    fmt = lambda v: f"₹{v:,.0f}" if v else "—"  # noqa: E731
    st.divider()
    kpi_row([
        ("Optimal price point", fmt(points["optimal_price_point"]), "target", "Too cheap = too expensive"),
        ("Indifference point", fmt(points["indifference_price_point"]), "price", "Cheap = expensive"),
        ("Acceptable range", f"{fmt(study['acceptable_range'][0])} – {fmt(study['acceptable_range'][1])}", "flow", "Marginal cheapness → expensiveness"),
        ("Participants", f"{study['participants']}", "users", f"Reference {fmt(study['reference_price'])}"),
    ])
    palette = colors()
    figure = go.Figure()
    names = {"too_cheap": "Too cheap", "cheap": "Cheap / bargain", "expensive": "Expensive", "too_expensive": "Too expensive"}
    for index, (key, label) in enumerate(names.items()):
        figure.add_trace(go.Scatter(x=study["grid"], y=study["curves"][key], name=label, mode="lines",
                                    line=dict(width=2, color=palette[index], dash="dot" if key in ("cheap", "expensive") else "solid"),
                                    hovertemplate=f"{label}<br>₹%{{x:,.0f}}: %{{y:.0%}}<extra></extra>"))
    low, high = study["acceptable_range"]
    if low and high:
        figure.add_vrect(x0=low, x1=high, fillcolor=palette[2], opacity=0.08, line_width=0,
                         annotation_text="Acceptable range", annotation_position="top left")
    if points["optimal_price_point"]:
        figure.add_vline(x=points["optimal_price_point"], line_dash="dash", line_width=1,
                         annotation_text=f"OPP {fmt(points['optimal_price_point'])}")
    figure.update_layout(xaxis_title="Price (₹)", yaxis=dict(tickformat=".0%", title="Share of participants"),
                         legend=dict(orientation="h", y=-0.18), hovermode="x unified")
    with st.container(border=True):
        section_title("Price sensitivity curves")
        chart(figure, 420, key="vw_curves")
    segment_prices = pd.DataFrame(study["segment_fair_price"].items(), columns=["Segment", "Fair price (₹)"])
    st.dataframe(segment_prices, width="stretch", hide_index=True)


def render(users: list[dict]) -> None:
    page_header(
        "Research Lab",
        "Run quantitative product experiments on your synthetic audience: A/B concept tests with paired "
        "significance testing, and Van Westendorp pricing studies.",
        eyebrow="Experiment", badges=("stat", "simulated"),
    )
    if len(users) < 5:
        empty_state("Not enough participants", "Generate at least 5 synthetic users to run experiments.", "target")
        return
    concept_tab, pricing_tab, history_tab = st.tabs(["A/B concept test", "Pricing study", "History"])
    with concept_tab:
        _concept_tab(users)
    with pricing_tab:
        _pricing_tab(users)
    with history_tab:
        experiments = st.session_state["experiments"]
        studies = st.session_state["pricing_studies"]
        if experiments:
            st.markdown("**Concept tests**")
            st.dataframe(pd.DataFrame([{
                "Concept A": e["concept_a"]["name"], "Concept B": e["concept_b"]["name"], "Winner": e["winner"],
                "p-value": e["p_value"], "Effect (d_z)": e["cohens_dz"], "n": e["participants"], "Run at": e.get("created_at", ""),
            } for e in experiments]), width="stretch", hide_index=True)
        if studies:
            st.markdown("**Pricing studies**")
            st.dataframe(pd.DataFrame([{
                "Reference price": s["reference_price"], "Optimal price": s["price_points"]["optimal_price_point"],
                "Acceptable from": s["acceptable_range"][0], "Acceptable to": s["acceptable_range"][1],
                "n": s["participants"], "Run at": s.get("created_at", ""),
            } for s in studies]), width="stretch", hide_index=True)
        if not experiments and not studies:
            st.caption("Experiments you run are persisted and listed here.")
