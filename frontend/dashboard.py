from __future__ import annotations

from collections import Counter
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.components import (
    chart, colors, empty_state, insight_card, kpi_row, page_header, section_title,
)
from frontend.data import create_demo_users, feature_frame
from frontend.state import add_users
from modules.insights import generate_insights
from modules.text_analytics import sentiment_score


def _onboarding() -> None:
    empty_state(
        "Your research workspace is empty",
        "Generate a starter cohort of 24 synthetic users with the full pipeline (persona, "
        "behaviour, psychology, interview and product evaluation), or build your own in Synthetic Users.",
        "users",
    )
    st.write("")
    left, middle, right = st.columns([1, 1.2, 1])
    with middle:
        if st.button("Generate starter cohort", type="primary", width="stretch"):
            with st.spinner("Generating 24 synthetic users…"):
                add_users(create_demo_users(), "Starter cohort (seed 2026)")
            st.rerun()
        st.caption("Or open **Synthetic Users** in the sidebar to configure a custom cohort.")


def _growth_chart(users: list[dict]) -> None:
    trend = pd.DataFrame({"created_at": pd.to_datetime([u.get("created_at") for u in users], utc=True, errors="coerce")})
    trend = trend.dropna()
    if trend.empty:
        st.caption("Creation dates are not available.")
        return
    trend["date"] = trend["created_at"].dt.tz_convert(None).dt.date
    daily = trend.groupby("date").size().rename("created").reset_index().sort_values("date")
    daily["cumulative"] = daily["created"].cumsum()
    daily["date"] = pd.to_datetime(daily["date"])
    if len(daily) == 1:
        # One creation day: a trend line would be a single point, so show the day's total as a bar.
        figure = px.bar(daily, x="date", y="cumulative", text="cumulative",
                        labels={"date": "Date", "cumulative": "Synthetic users"},
                        color_discrete_sequence=colors()[:1])
        figure.update_traces(width=86_400_000 * 0.35, textposition="outside",
                             hovertemplate="%{x|%b %d, %Y}<br>%{y} users in workspace<extra></extra>")
        day = daily["date"].iloc[0]
        figure.update_xaxes(range=[day - pd.Timedelta(days=3), day + pd.Timedelta(days=3)])
        st.caption("All users were created on one day; the trend fills in as you add cohorts on later days.")
    else:
        figure = px.area(daily, x="date", y="cumulative", markers=True,
                         labels={"date": "Date", "cumulative": "Synthetic users"},
                         color_discrete_sequence=colors()[:1])
        figure.update_traces(line_width=2, marker_size=8,
                             hovertemplate="%{x|%b %d, %Y}<br>%{y} users in workspace<extra></extra>")
    figure.update_layout(showlegend=False, xaxis_title=None, yaxis=dict(rangemode="tozero"),
                         xaxis=dict(tickformat="%b %d", dtick=86_400_000))
    chart(figure, 280)


def _feature_chart(features: pd.DataFrame) -> None:
    if features.empty:
        st.caption("No product evaluations yet.")
        return
    summary = features.groupby("feature", as_index=False).agg(
        rating=("rating", "mean"), responses=("rating", "count")).sort_values("rating")
    figure = px.bar(summary, x="rating", y="feature", orientation="h",
                    text=summary["rating"].map(lambda v: f"{v:.2f}"), custom_data=["responses"],
                    color_discrete_sequence=colors()[:1],
                    labels={"rating": "Average rating (1–5)", "feature": ""})
    figure.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=4,
                         hovertemplate="%{y}<br>%{x:.2f} / 5 · %{customdata[0]} responses<extra></extra>")
    figure.update_layout(xaxis=dict(range=[0, 5.4]), showlegend=False)
    chart(figure, 280)


def _segment_chart(users: list[dict]) -> None:
    counts = Counter(str(u.get("customer_segment", "Unspecified")) for u in users)
    frame = pd.DataFrame(counts.items(), columns=["Segment", "Users"]).sort_values("Users", ascending=False)
    figure = px.pie(frame, values="Users", names="Segment", hole=0.62, color_discrete_sequence=colors())
    figure.update_traces(textinfo="percent", textposition="inside",
                         marker=dict(line=dict(color="rgba(0,0,0,0)", width=2)),
                         hovertemplate="%{label}<br>%{value} users (%{percent})<extra></extra>")
    figure.update_layout(legend=dict(orientation="h", y=-0.12, x=0))
    chart(figure, 280)


def _recent_users(users: list[dict]) -> None:
    ordered = sorted(users, key=lambda u: str(u.get("created_at", "")), reverse=True)[:6]
    for user in ordered:
        name = escape(str(user.get("name", "Synthetic user")))
        role = escape(str(user.get("occupation", "—")).title())
        motive = escape(str((user.get("psychology") or {}).get("purchase_motivation", "")))
        st.markdown(
            f'<div class="list-row"><div class="avatar" style="width:32px;height:32px;flex-basis:32px;font-size:13px">{name[:1]}</div>'
            f'<div class="list-copy"><strong>{name}, {escape(str(user.get("age", "")))}</strong>'
            f'<span>{role} · {escape(str(user.get("location", "")))}</span></div>'
            f'<span class="tag">{motive or escape(str(user.get("customer_segment", "")))}</span></div>',
            unsafe_allow_html=True,
        )


def _activity(activities: list[dict]) -> None:
    if not activities:
        st.caption("Workspace activity will appear here.")
        return
    for item in activities[:6]:
        st.markdown(
            f'<div class="list-row"><span class="dot-mark"></span><div class="list-copy">'
            f'<strong>{escape(str(item.get("title", "")))}</strong><span>{escape(str(item.get("detail", "")))}</span></div>'
            f'<span class="list-time">{escape(str(item.get("time", "")))}</span></div>',
            unsafe_allow_html=True,
        )


def render(users, activities, interviews, journeys, multi_agent_runs) -> None:
    page_header(
        "Research Dashboard",
        "A live overview of your synthetic audience, simulated research activity, trained models and "
        "the insights generated from them.",
        eyebrow="Workspace overview",
        badges=("data", "simulated"),
    )
    if not users:
        _onboarding()
        return

    state = st.session_state
    features = feature_frame(users)
    average_rating = float(features["rating"].mean()) if not features.empty else 0.0
    simulations = (len(journeys) + len(multi_agent_runs) + len(state.get("funnel_runs", []))
                   + len(state.get("focus_groups", [])) + len(state.get("experiments", []))
                   + len(state.get("pricing_studies", [])))
    sentiments = [sentiment_score(item.get("answer", "")) for item in interviews[-300:]]
    avg_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0.0
    model = next((r for r in reversed(state.get("ml_runs", [])) if r.get("model_type") == "conversion_propensity"), None)

    kpi_row([
        ("Synthetic users", f"{len(users):,}", "users", f"{len({u.get('customer_segment') for u in users})} customer segments"),
        ("Interview responses", f"{len(interviews):,}", "chat", f"Average sentiment {avg_sentiment:+.2f}"),
        ("Experiments run", f"{simulations:,}", "flow", "Journeys, funnels, focus groups and tests"),
        ("Avg feature rating", f"{average_rating:.2f}", "star", "Simulated rating on a 1–5 scale"),
        ("Conversion model AUC", f"{model['metrics']['roc_auc']:.2f}" if model else "Not trained",
         "brain", f"{model['selected_model']} · hold-out" if model else "Train it in ML Studio"),
    ])
    st.write("")

    left, right = st.columns([1.15, 1])
    with left, st.container(border=True):
        section_title("Audience growth", "Cumulative synthetic users by creation date")
        _growth_chart(users)
    with right, st.container(border=True):
        section_title("Product feature ratings", "Average simulated rating per feature")
        _feature_chart(features)

    a, b, c = st.columns([0.9, 1, 1.25])
    with a, st.container(border=True):
        section_title("Customer segments", "Share of synthetic users")
        _segment_chart(users)
    with b, st.container(border=True):
        section_title("Recent users", "Latest profiles and their primary motivation")
        _recent_users(users)
    with c, st.container(border=True):
        section_title("Top insights", "Generated from your workspace data")
        found = generate_insights(
            users, interviews, state.get("funnel_runs"), state.get("experiments"),
            state.get("pricing_studies"), state.get("focus_groups"), state.get("ml_runs"),
        )
        for item in found[:3]:
            insight_card(item)
        if not found:
            st.caption("Run experiments to generate insights.")
        st.caption("See **Insights & Actions** for the full list.")

    with st.container(border=True):
        section_title("Recent activity", "Persisted audit log of workspace actions")
        _activity(activities)
    st.caption("All profiles, scores and findings are simulated. They are hypotheses, not observed customer data.")
