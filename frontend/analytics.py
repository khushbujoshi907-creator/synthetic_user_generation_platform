from __future__ import annotations

from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.components import SEQUENTIAL, colors, theme, page_header, section_title, style_plotly
from frontend.data import feature_frame, SEGMENTS


def render(
    users: list[dict],
    interviews: list[dict],
    journeys: list[dict],
    multi_agent_runs: list[dict],
) -> None:
    CHART_COLORS = colors()
    page_header(
        "Research Analytics",
        "Compare synthetic participant profiles and research outputs across every persisted data source.",
        eyebrow="Intelligence", badges=("data", "simulated"),
    )
    if not users:
        st.info("Generate synthetic users to populate research analytics.")
        return

    user_by_id = {str(user["user_id"]): user for user in users}
    filter_col, participant_col, source_col = st.columns([1, 1.5, 1.3])
    with filter_col:
        selected_segment = st.selectbox("Customer segment", ["All segments"] + SEGMENTS[1:])
    with participant_col:
        selected_ids = st.multiselect(
            "Participants (optional)",
            list(user_by_id),
            format_func=lambda user_id: (
                f"{user_by_id[user_id].get('name', 'Synthetic user')} · {user_id[:8]}"
            ),
            help="Leave empty to include all participants in the selected segment.",
        )
    with source_col:
        selected_sources = st.multiselect(
            "Research data sources",
            ["Persona & behaviour", "Interview responses", "Product evaluations",
             "Journey simulations", "Role-based simulations"],
            default=["Persona & behaviour", "Interview responses", "Product evaluations",
                     "Journey simulations", "Role-based simulations"],
        )
    if selected_segment == "All segments":
        filtered_users = users
    else:
        filtered_users = [user for user in users if user.get("customer_segment") == selected_segment]
    if selected_ids:
        filtered_users = [
            user for user in filtered_users if str(user.get("user_id")) in selected_ids
        ]
    filtered_ids = {user["user_id"] for user in filtered_users}
    features = feature_frame(filtered_users)

    if not selected_sources:
        st.info("Select at least one research data source to display analytics.")
        return

    if "Product evaluations" in selected_sources:
        st.subheader("Product feature comparison")
    if "Product evaluations" in selected_sources and not features.empty:
        summary = features.groupby("feature", as_index=False).agg(
            average_rating=("rating", "mean"),
            responses=("rating", "count"),
        ).sort_values("average_rating", ascending=False)
        chart = px.bar(
            summary,
            x="feature",
            y="average_rating",
            text_auto=".2f",
            color="average_rating",
            color_continuous_scale=SEQUENTIAL[theme()],
        )
        chart.update_layout(height=330, yaxis=dict(range=[0, 5.2]), xaxis_title=None, coloraxis_showscale=False)
        st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
        st.dataframe(summary, width="stretch", hide_index=True)
    elif "Product evaluations" in selected_sources:
        st.info("No feature evaluation data for this participant filter.")

    if "Persona & behaviour" in selected_sources:
        segment_col, behaviour_col = st.columns(2)
        with segment_col:
            section_title("Customer segment analysis")
            segment_counts = pd.DataFrame(
                Counter(user.get("customer_segment", "Unspecified") for user in filtered_users).items(),
                columns=["Segment", "Profiles"],
            )
            chart = px.pie(
                segment_counts,
                values="Profiles",
                names="Segment",
                hole=.62,
                color_discrete_sequence=CHART_COLORS,
            )
            chart.update_layout(height=300)
            st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
        with behaviour_col:
            section_title("Behaviour insights")
            behaviour_counts = pd.DataFrame(
                Counter(user.get("behavior", "Unspecified") for user in filtered_users).items(),
                columns=["Behaviour", "Profiles"],
            ).sort_values("Profiles")
            chart = px.bar(
                behaviour_counts,
                x="Profiles",
                y="Behaviour",
                orientation="h",
                color_discrete_sequence=CHART_COLORS[:1],
                text="Profiles",
            )
            chart.update_layout(height=300, xaxis_title=None, yaxis_title=None)
            st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})

        psychology_counts = pd.DataFrame(
            Counter(
                str(user.get("psychology", {}).get("risk_taking", "Not available")).title()
                for user in filtered_users
            ).items(),
            columns=["Simulated risk-taking", "Profiles"],
        )
        section_title("Psychological profile summary", "Simulated risk-taking trait from the current psychology module")
        chart = px.bar(
            psychology_counts,
            x="Simulated risk-taking",
            y="Profiles",
            color_discrete_sequence=CHART_COLORS[:1],
            text="Profiles",
        )
        chart.update_layout(height=250, xaxis_title=None, yaxis_title="Synthetic profiles")
        st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})

    if "Interview responses" in selected_sources:
        st.subheader("Interview response analysis")
    relevant_interviews = [
        item for item in interviews
        if item.get("user_id") in filtered_ids
    ]
    if "Interview responses" in selected_sources and relevant_interviews:
        interview_frame = pd.DataFrame(relevant_interviews)
        if "confidence_score" in interview_frame:
            confidence_summary = interview_frame.groupby("question", as_index=False).agg(
                average_confidence=("confidence_score", "mean"),
                responses=("confidence_score", "count"),
            ).sort_values("average_confidence", ascending=False)
            chart = px.bar(
                confidence_summary,
                x="average_confidence",
                y="question",
                orientation="h",
                text_auto=".0f",
                color_discrete_sequence=CHART_COLORS[:1],
                labels={"average_confidence": "Average simulated confidence", "question": "Research question"},
            )
            chart.update_layout(
                height=300,
                xaxis=dict(range=[0, 100], title="Average simulated confidence (%)"),
                yaxis_title=None,
            )
            st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
        st.dataframe(
            interview_frame[[
                column for column in ("user_name", "question", "answer", "confidence_score")
                if column in interview_frame.columns
            ]],
            width="stretch",
            hide_index=True,
        )
    elif "Interview responses" in selected_sources:
        st.caption("No interview responses are available for this participant filter.")

    if "Journey simulations" in selected_sources:
        st.subheader("User journey analysis")
    relevant_journeys = [run for run in journeys if run.get("user_id") in filtered_ids]
    if "Journey simulations" in selected_sources and relevant_journeys:
        journey_counts = Counter(step for run in relevant_journeys for step in run["steps"])
        journey_frame = pd.DataFrame(journey_counts.items(), columns=["Journey step", "Runs"])
        chart = px.bar(
            journey_frame,
            x="Runs",
            y="Journey step",
            orientation="h",
            color_discrete_sequence=CHART_COLORS[1:2],
            text="Runs",
        )
        chart.update_layout(height=300, xaxis_title="Simulated journey occurrences", yaxis_title=None)
        st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
        st.caption(f"{len(relevant_journeys)} journey simulation(s) included in this filter.")
    elif "Journey simulations" in selected_sources:
        st.caption("Run a journey simulation to see stage-level analysis.")

    if "Role-based simulations" in selected_sources:
        st.subheader("Role-based simulation results")
    relevant_runs = [run for run in multi_agent_runs if run.get("user_id") in filtered_ids]
    if "Role-based simulations" in selected_sources and relevant_runs:
        agent_frame = pd.DataFrame([
            {
                "Participant": run["user_name"],
                "Confidence": run["simulation_result"]["confidence_score"],
                "Research question": run["research_question"],
                "Insight": run["final_research_insights"][0],
            }
            for run in relevant_runs
        ])
        chart = px.bar(
            agent_frame,
            x="Participant",
            y="Confidence",
            color_discrete_sequence=CHART_COLORS[:1],
        )
        chart.update_layout(height=280, yaxis=dict(range=[0, 100]), xaxis_title=None)
        st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
        st.dataframe(agent_frame, width="stretch", hide_index=True)
    elif "Role-based simulations" in selected_sources:
        st.caption("Run the multi-agent interaction simulation to see its results.")

    st.subheader("Product insights")
    if "Product evaluations" in selected_sources and not features.empty:
        winner = features.groupby("feature")["rating"].mean().sort_values(ascending=False)
        top_feature = winner.index[0]
        st.markdown(
            f'<div class="insight-box"><b>Exploratory hypothesis</b> · '
            f'{top_feature} has the highest simulated rating ({winner.iloc[0]:.1f}/5) '
            f'in the selected audience. Validate the concept with real participants before making product decisions.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.caption("Feature evaluation data is needed to derive a comparative hypothesis.")
    st.caption("All charts and recommendations summarize synthetic simulations, not observed customer research.")
