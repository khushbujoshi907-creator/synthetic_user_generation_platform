from __future__ import annotations

from collections import Counter
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.components import SEQUENTIAL, colors, theme, page_header, section_title, style_plotly


def render(users: list[dict]) -> None:
    CHART_COLORS = colors()
    page_header(
        "Behaviour Analysis",
        "Compare simulated decision patterns, price sensitivity and shopping habits across your audience.",
        eyebrow="Understand", badges=("simulated",),
    )
    if not users:
        st.info("Generate synthetic users to see behaviour insights.")
        return
    st.caption("Behaviour labels are generated from persona attributes; they are not observed customer behaviour.")
    segment_options = ["All segments"] + sorted({
        str(user.get("customer_segment", "Unspecified")) for user in users
    })
    selected_segment = st.selectbox("Filter customer segment", segment_options)
    filtered_users = (
        users if selected_segment == "All segments"
        else [user for user in users if user.get("customer_segment") == selected_segment]
    )
    if not filtered_users:
        st.info("No profiles match this segment.")
        return

    high_sensitivity = sum(user.get("price_sensitivity") == "High" for user in filtered_users)
    frequent_shoppers = sum(user.get("purchase_habit") == "Frequent" for user in filtered_users)
    high_discount = sum(user.get("discount_preference") == "High" for user in filtered_users)
    metric_cols = st.columns(4)
    for column, label, value, note in zip(
        metric_cols,
        ("Profiles analyzed", "High price sensitivity", "Frequent shoppers", "High discount preference"),
        (len(filtered_users), high_sensitivity, frequent_shoppers, high_discount),
        ("Current audience filter", "Simulated attribute", "Interest-derived habit", "Income-derived attribute"),
    ):
        column.metric(label, value, help=note)

    a, b = st.columns(2)
    with a:
        section_title("Price sensitivity", "A simulated indicator derived from persona attributes")
        values = pd.DataFrame(Counter(user.get("price_sensitivity", "Unknown") for user in filtered_users).items(),
                              columns=["Sensitivity", "Users"])
        chart = px.bar(values, x="Sensitivity", y="Users", color="Sensitivity",
                       color_discrete_map={"High": CHART_COLORS[2], "Medium": CHART_COLORS[0], "Low": CHART_COLORS[1]})
        chart.update_layout(height=310, showlegend=False,                             xaxis_title=None, yaxis_title=None)
        st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
    with b:
        section_title("Purchase habits")
        values = pd.DataFrame(Counter(user.get("purchase_habit", "Unknown") for user in filtered_users).items(),
                              columns=["Habit", "Users"])
        chart = px.pie(values, values="Users", names="Habit", hole=.62,
                       color_discrete_sequence=CHART_COLORS)
        chart.update_layout(height=310, legend_title=None)
        st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})

    section_title("Decision-making style & discount preference")
    rows = [{"Participant": user.get("name", "Synthetic user"),
             "Decision style": user.get("decision_style", "—"),
             "Discount preference": user.get("discount_preference", "—"),
             "Behaviour": user.get("behavior", "—"),
             "Segment": user.get("customer_segment", "—")} for user in filtered_users]
    frame = pd.DataFrame(rows)
    summary = frame.groupby(["Decision style", "Discount preference"], as_index=False).size()
    chart = px.density_heatmap(summary, x="Discount preference", y="Decision style", z="size",
                               histfunc="sum", color_continuous_scale=SEQUENTIAL[theme()])
    chart.update_layout(height=300,
                        coloraxis_colorbar_title="Profiles",
                        xaxis_title="Discount preference",
                        yaxis_title="Decision-making style")
    st.plotly_chart(style_plotly(chart), width="stretch", config={"displayModeBar": False})
    st.dataframe(frame, width="stretch", hide_index=True)

    st.subheader("Behaviour profiles")
    for start in range(0, min(len(filtered_users), 12), 3):
        card_columns = st.columns(3)
        for column, user in zip(card_columns, filtered_users[start:start + 3]):
            name = escape(str(user.get("name", "Synthetic user")))
            behavior = escape(str(user.get("behavior", "Not available")))
            decision = escape(str(user.get("decision_style", "Not available")))
            price = escape(str(user.get("price_sensitivity", "Not available")))
            shopping = escape(str(user.get("purchase_habit", "Not available")))
            discount = escape(str(user.get("discount_preference", "Not available")))
            with column:
                st.markdown(
                    f'<div class="profile-card"><div class="profile-name">{name}</div>'
                    f'<div class="profile-meta">{behavior}</div>'
                    f'<div class="small-muted">Decision pattern</div><strong>{decision}</strong>'
                    f'<div class="dashboard-summary-line"><span>Price sensitivity</span><strong>{price}</strong></div>'
                    f'<div class="dashboard-summary-line"><span>Purchase habit</span><strong>{shopping}</strong></div>'
                    f'<div class="dashboard-summary-line"><span>Discount preference</span><strong>{discount}</strong></div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
