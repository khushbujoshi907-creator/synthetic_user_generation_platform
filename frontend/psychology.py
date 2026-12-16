from __future__ import annotations

from html import escape

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.components import DIVERGING, chart, colors, empty_state, meter, page_header, section_title, theme
from frontend.data import user_label
from modules.psychometrics import BIG_FIVE, CONSUMER_TRAITS

ATTRIBUTE_SOURCES = {
    "Risk taking": ("psychology", "risk_taking"),
    "Brand loyalty": ("psychology", "brand_loyalty"),
    "Technology adoption": ("psychology", "technology_adoption"),
    "Price sensitivity": ("psychology", "price_sensitivity"),
    "Trust level": ("psychology", "trust_level"),
    "Purchase motivation": ("psychology", "purchase_motivation"),
    "Impulse buying": ("psychology", "impulse_buying"),
    "Decision making": ("persona", "decision_style"),
}
LABEL = lambda key: key.replace("_", " ").title()  # noqa: E731


def _attribute_value(user: dict, attribute: str) -> str:
    source, key = ATTRIBUTE_SOURCES[attribute]
    container = user if source == "persona" else (user.get(source) or {})
    value = container.get(key)
    return "Not available" if value is None else str(value).replace("_", " ").title()


def _scores_frame(users: list[dict]) -> pd.DataFrame:
    rows = []
    for user in users:
        psychology = user.get("psychology") or {}
        big_five, traits = psychology.get("big_five") or {}, psychology.get("trait_scores") or {}
        if not big_five:
            continue
        rows.append({"user_id": user["user_id"], "name": user.get("name"),
                     **{LABEL(t): big_five.get(t) for t in BIG_FIVE},
                     **{LABEL(t): traits.get(t) for t in CONSUMER_TRAITS}})
    return pd.DataFrame(rows)


def _radar(user: dict, cohort: pd.DataFrame) -> None:
    big_five = (user.get("psychology") or {}).get("big_five") or {}
    axes = [LABEL(t) for t in BIG_FIVE]
    palette = colors()
    figure = go.Figure()
    figure.add_trace(go.Scatterpolar(r=[cohort[a].mean() for a in axes] + [cohort[axes[0]].mean()],
                                     theta=axes + [axes[0]], name="Cohort average", fill="toself",
                                     line=dict(color=palette[2], width=2, dash="dot"), opacity=0.55))
    figure.add_trace(go.Scatterpolar(r=[big_five.get(t, 0) for t in BIG_FIVE] + [big_five.get(BIG_FIVE[0], 0)],
                                     theta=axes + [axes[0]], name=str(user.get("name")), fill="toself",
                                     line=dict(color=palette[0], width=2), opacity=0.8))
    figure.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 1], showticklabels=False)),
                         legend=dict(orientation="h", y=-0.1))
    chart(figure, 340, key="ocean_radar")


def render(users: list[dict]) -> None:
    page_header(
        "Psychological Profiling",
        "Big Five (OCEAN) traits conditioned on each persona's occupation, age and interests, and the "
        "consumer traits derived from them. These are exploratory research hypotheses, not assessments.",
        eyebrow="Understand", badges=("simulated",),
    )
    if not users:
        empty_state("No profiles yet", "Generate synthetic users to view psychological profiles.", "brain")
        return
    scores = _scores_frame(users)
    if scores.empty:
        st.info("These users were created before psychometrics were available. Re-save them in Synthetic Users to compute traits.")
        return

    profile_tab, cohort_tab, attribute_tab = st.tabs(["Individual profile", "Cohort traits", "Attribute explorer"])
    by_id = {u["user_id"]: u for u in users if u["user_id"] in set(scores["user_id"])}

    with profile_tab:
        selected_id = st.selectbox("Synthetic user", list(by_id), format_func=lambda i: user_label(by_id[i]))
        user = by_id[selected_id]
        psychology = user.get("psychology") or {}
        left, right = st.columns([1.15, 1])
        with left, st.container(border=True):
            section_title("Big Five profile", "Compared with the cohort average (0–1 scale)")
            _radar(user, scores)
        with right, st.container(border=True):
            section_title("Consumer traits", f"Primary motivation: {psychology.get('purchase_motivation', '—')}")
            traits = psychology.get("trait_scores") or {}
            html = "".join(
                f'<div class="kv"><span>{LABEL(t)}</span><strong>{str(psychology.get(t, "")).title()} · {traits.get(t, 0):.2f}</strong></div>{meter(traits.get(t, 0))}'
                for t in CONSUMER_TRAITS
            )
            st.markdown(html, unsafe_allow_html=True)
            st.caption(psychology.get("method", ""))

    with cohort_tab:
        trait_columns = [LABEL(t) for t in BIG_FIVE + CONSUMER_TRAITS]
        long = scores.melt(id_vars=["name"], value_vars=trait_columns, var_name="Trait", value_name="Score")
        figure = px.box(long, x="Score", y="Trait", points="all", color_discrete_sequence=colors()[:1],
                        hover_data=["name"])
        figure.update_traces(marker_size=5, jitter=0.4)
        figure.update_layout(xaxis=dict(range=[0, 1]), yaxis_title=None)
        with st.container(border=True):
            section_title("Trait distributions", f"{len(scores)} synthetic users · each dot is one user")
            chart(figure, 470, key="trait_box")
        corr = scores[trait_columns].corr().round(2)
        heat = px.imshow(corr, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale=DIVERGING[theme()], aspect="auto")
        heat.update_layout(coloraxis_colorbar_title="r")
        with st.container(border=True):
            section_title("Trait correlations", "Pearson r across the cohort; derived traits correlate with OCEAN by construction")
            chart(heat, 520, key="trait_corr")

    with attribute_tab:
        selected = st.multiselect("Profile attributes", list(ATTRIBUTE_SOURCES),
                                  default=["Risk taking", "Brand loyalty", "Technology adoption", "Trust level"])
        rows = [{"User": u.get("name"), "User ID": u.get("user_id"), "Attribute": a, "Simulated value": _attribute_value(u, a)}
                for u in users for a in selected]
        if rows:
            frame = pd.DataFrame(rows)
            distribution = frame.groupby(["Attribute", "Simulated value"], as_index=False).size()
            figure = px.bar(distribution, x="Attribute", y="size", color="Simulated value", barmode="group",
                            color_discrete_sequence=colors(), labels={"size": "Synthetic users"})
            figure.update_traces(marker_cornerradius=4)
            figure.update_layout(xaxis_title=None)
            chart(figure, 360, key="attr_dist")
            st.dataframe(frame, width="stretch", hide_index=True)
        with st.expander("Method notes"):
            st.write(
                "Module 4 now uses `modules/psychometrics.py`: OCEAN priors start at 0.5, are shifted by occupation, "
                "interests and age (maturity effect), then perturbed with seeded Gaussian noise (σ = 0.11). Consumer traits "
                "are weighted combinations of OCEAN scores and demographics. Price sensitivity defers to Module 2's "
                "income-based value so the modules never contradict each other."
            )
