from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.module6 import DEFAULT_FEATURES, test_features
from frontend.components import SEQUENTIAL, chart, colors, empty_state, page_header, theme
from frontend.state import log_activity


def render(users: list[dict], activities: list[dict]) -> None:
    page_header(
        "Product Testing",
        "Evaluate product features with synthetic participants. Ratings reflect each persona's behaviour, "
        "price sensitivity, technology adoption, trust and impulsiveness.",
        eyebrow="Experiment", badges=("simulated",),
    )
    if not users:
        empty_state("No participants", "Generate synthetic users before evaluating features.", "star")
        return
    st.caption("Ratings, sentiment and purchase intention come from the connected local feature evaluator.")
    user_by_id = {user["user_id"]: user for user in users}
    with st.form("feature_test_form"):
        features = st.multiselect("Product features", DEFAULT_FEATURES, default=DEFAULT_FEATURES)
        custom = st.text_input("Add custom features (comma-separated)",
                               placeholder="Same Day Delivery, Easy Returns, Privacy Controls")
        audience = st.multiselect(
            "Synthetic participants",
            list(user_by_id),
            default=list(user_by_id),
            format_func=lambda user_id: (
                f"{user_by_id[user_id].get('name', 'Synthetic user')} · "
                f"{user_by_id[user_id].get('customer_segment', '—')} · {user_id[:8]}"
            ),
        )
        submitted = st.form_submit_button("Evaluate selected features", type="primary")
    if submitted:
        features = list(dict.fromkeys(features + [f.strip() for f in custom.split(",") if f.strip()]))
        if not features:
            st.error("Select at least one feature.")
        elif not audience:
            st.error("Select at least one synthetic user.")
        else:
            results = [result for user_id in audience
                       for result in test_features(user_by_id[user_id], features)]
            st.session_state["latest_feature_results"] = results
            log_activity(f"Evaluated {len(features)} product feature(s)", f"{len(audience)} synthetic profile(s) included")
            st.success(f"Evaluated {len(features)} feature(s) across {len(audience)} synthetic profile(s).")

    results = st.session_state.get("latest_feature_results", [])
    if results:
        frame = pd.DataFrame(results)
        summary = frame.groupby("feature", as_index=False).agg(
            rating=("rating", "mean"),
            responses=("rating", "count"),
        ).sort_values("rating", ascending=False)
        metric_cols = st.columns(3)
        metric_cols[0].metric("Features evaluated", summary["feature"].nunique())
        metric_cols[1].metric("Participant responses", len(frame))
        metric_cols[2].metric("Average rating", f"{frame['rating'].mean():.1f} / 5")

        average_tab, distribution_tab, responses_tab = st.tabs(
            ["Feature comparison", "Rating distribution", "Response details"]
        )
        with average_tab:
            figure = px.bar(
                summary,
                x="rating",
                y="feature",
                orientation="h",
                text_auto=".2f",
                color_discrete_sequence=colors()[:1],
                labels={"rating": "Average rating", "feature": "Product feature"},
            )
            figure.update_layout(
                height=330,
                xaxis=dict(range=[0, 5.2], title="Average rating (out of 5)"),
                yaxis_title=None,
            )
            chart(figure)
            st.dataframe(summary, width="stretch", hide_index=True)
        with distribution_tab:
            distribution = frame.groupby(["feature", "rating"], as_index=False).size()
            figure = px.bar(
                distribution,
                x="feature",
                y="size",
                color="rating",
                barmode="stack",
                color_continuous_scale=SEQUENTIAL[theme()],
                labels={"size": "Responses", "feature": "Product feature", "rating": "Rating"},
            )
            figure.update_layout(
                height=330,
                xaxis_title=None,
                yaxis_title="Participant responses",
                coloraxis_colorbar_title="Rating",
            )
            chart(figure)
        with responses_tab:
            st.dataframe(
                frame[["feature", "user_id", "rating", "sentiment", "purchase_intention", "reason"]],
                width="stretch",
                hide_index=True,
            )
        st.caption("Simulated evaluations are exploratory outputs, not observed customer feedback.")
    else:
        st.caption("Your feature evaluations will appear here.")
