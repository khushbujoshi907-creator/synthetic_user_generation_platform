from __future__ import annotations

import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend.components import chart, colors, page_header
from frontend.state import add_users
from frontend.data import OCCUPATIONS, prepare_persona_for_workspace
from modules.module1 import (
    AGE_GROUPS,
    EDUCATION_LEVELS,
    INCOME_RANGES,
    LOCATIONS,
    SHOPPING_PREFERENCES,
    analyze_persona_diversity,
    compare_personas,
    create_custom_persona,
    export_personas,
    generate_bulk_personas,
    suggest_personas,
)


INDUSTRIES = [
    "Any industry", "Technology", "Retail", "Fashion", "Education",
    "Healthcare", "Travel", "Finance", "Entertainment",
]


def _persona_label(persona: dict[str, Any]) -> str:
    return f"{persona.get('name', 'Synthetic user')} · {str(persona.get('user_id', ''))[:8]}"


def _save_personas(personas: list[dict[str, Any]], source: str) -> list[dict[str, Any]]:
    enriched = [prepare_persona_for_workspace(persona) for persona in personas]
    return add_users(enriched, source)


def _render_cards(personas: list[dict[str, Any]]) -> None:
    if not personas:
        return
    for start in range(0, len(personas), 3):
        columns = st.columns(3)
        for column, persona in zip(columns, personas[start:start + 3]):
            interests = ", ".join(persona.get("interests", []))
            with column:
                st.markdown(
                    f"""
                    <div class="profile-card">
                      <div class="profile-name">{html.escape(str(persona.get("name", "Synthetic user")))}, {persona.get("age", "—")}</div>
                      <div class="profile-meta">{html.escape(str(persona.get("occupation", "—")))} · {html.escape(str(persona.get("location", "—")))}</div>
                      <div class="small-muted">ID · {html.escape(str(persona.get("user_id", "—"))[:8])}</div>
                      <div style="margin:10px 0"><span class="tag">{html.escape(interests)}</span></div>
                      <div class="small-muted">Education <b>{html.escape(str(persona.get("education", "—")))}</b> ·
                      Income <b>{html.escape(str(persona.get("income_range", "—")))}</b></div>
                      <div class="small-muted" style="margin-top:7px">Shopping <b>{html.escape(str(persona.get("shopping_preference", "—")))}</b></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def _render_diversity_chart(dimension: str, values: dict[str, int]) -> None:
    figure = go.Figure(
        go.Bar(
            x=list(values.keys()),
            y=list(values.values()),
            marker_color=colors()[0],
            marker_cornerradius=4,
            text=list(values.values()),
            textposition="auto",
        )
    )
    figure.update_layout(title=dimension.title(), xaxis_title=None, yaxis_title="Personas")
    chart(figure, 280, key=f"diversity_{dimension}")


def render(users: list[dict[str, Any]]) -> None:
    page_header(
        "Persona Studio",
        "Create, suggest, analyze, compare and export synthetic research participants.",
        eyebrow="Workspace", badges=("simulated",),
    )
    st.caption("All profiles are synthetic. Smart suggestions use transparent local rules; no AI model or external API is called.")
    create_tab, suggestion_tab, bulk_tab, diversity_tab, compare_tab, export_tab = st.tabs(
        ["Custom builder", "Smart suggestions", "Bulk generation", "Diversity", "Compare", "Export"]
    )

    with create_tab:
        st.subheader("Build a persona")
        with st.form("custom_persona_form"):
            first, second = st.columns(2)
            with first:
                name = st.text_input("Name", max_chars=80)
                age = st.number_input("Age", min_value=18, max_value=100, value=30, step=1)
                occupation = st.text_input("Occupation", max_chars=100)
                education = st.selectbox("Education", EDUCATION_LEVELS)
            with second:
                location = st.text_input("Location", max_chars=100)
                income = st.selectbox("Income range", INCOME_RANGES)
                interests = st.text_input("Interests (comma-separated)", placeholder="Technology, Travel, Fitness")
                shopping = st.selectbox("Shopping preferences", SHOPPING_PREFERENCES)
            submitted = st.form_submit_button("Create persona", type="primary")
        if submitted:
            try:
                persona = create_custom_persona(
                    name, int(age), occupation, education, location, income, interests, shopping,
                )
                saved = _save_personas([persona], "Created manually in Persona Studio")
                st.success(f"Created {saved[0]['name']} with unique ID {saved[0]['user_id']}.")
                _render_cards(saved)
            except ValueError as error:
                st.error(str(error))

    with suggestion_tab:
        st.subheader("Suggest audience profiles")
        with st.form("persona_suggestions_form"):
            target = st.text_input("Target audience", placeholder="First-time online shoppers")
            first, second, third = st.columns(3)
            with first:
                industry = st.selectbox("Industry", INDUSTRIES)
                age_group = st.selectbox("Age group", ["Any age"] + AGE_GROUPS)
            with second:
                occupation_filter = st.selectbox("Occupation", ["Infer from industry", "Any occupation"] + OCCUPATIONS)
                income_category = st.selectbox(
                    "Income category",
                    ["Any income", "Low", "Lower-middle", "Middle", "Upper-middle", "High"] + INCOME_RANGES,
                )
            with third:
                location_filter = st.selectbox("Location", ["Any location"] + LOCATIONS)
                suggestion_count = st.slider("Number of suggestions", 1, 25, 5)
            submit_suggestions = st.form_submit_button("Generate suggestions", type="primary")
        if submit_suggestions:
            try:
                suggestions = suggest_personas(
                    target_audience=target,
                    industry="" if industry == "Any industry" else industry,
                    age_group="" if age_group == "Any age" else age_group,
                    occupation=(
                        "" if occupation_filter in ("Infer from industry", "Any occupation")
                        else occupation_filter
                    ),
                    income_category="" if income_category == "Any income" else income_category,
                    location="" if location_filter == "Any location" else location_filter,
                    count=suggestion_count,
                )
                saved = _save_personas(suggestions, f"Rule-based suggestions for {target.strip()}")
                st.success(f"Generated and added {len(saved)} rule-based synthetic suggestion(s).")
                st.info("Suggestions are created from the selected criteria using local rules, not an AI model.")
                _render_cards(saved)
            except (ValueError, RuntimeError) as error:
                st.error(str(error))

    with bulk_tab:
        st.subheader("Generate a persona cohort")
        with st.form("bulk_persona_form"):
            first, second = st.columns(2)
            with first:
                bulk_count = st.selectbox("Number of personas", [10, 25, 50, 100])
                occupation_filter = st.selectbox("Occupation filter", ["Any occupation"] + OCCUPATIONS, key="bulk_occupation")
            with second:
                apply_age_filter = st.checkbox("Apply age filter")
                age_range = st.slider("Age range", 18, 100, (18, 45), disabled=not apply_age_filter)
            generate_bulk = st.form_submit_button("Generate persona cohort", type="primary")
        if generate_bulk:
            try:
                cohort = generate_bulk_personas(
                    count=bulk_count,
                    occupation=None if occupation_filter == "Any occupation" else occupation_filter,
                    age_range=age_range if apply_age_filter else None,
                )
                saved = _save_personas(cohort, f"Bulk generation · {bulk_count} requested profiles")
                st.success(f"Generated {len(saved)} personas.")
                st.metric("Total personas generated", len(saved))
                st.dataframe(pd.DataFrame(saved), width="stretch", hide_index=True)
            except (ValueError, RuntimeError) as error:
                st.error(str(error))

    with diversity_tab:
        st.subheader("Persona diversity analyzer")
        st.caption("The score is a heuristic summary of distributions, not a scientifically validated metric.")
        if not users:
            st.info("Create personas to view diversity analysis.")
        else:
            analysis = analyze_persona_diversity(users)
            score_col, count_col = st.columns(2)
            score_col.metric("Heuristic diversity score", f"{analysis['score']} / 100")
            count_col.metric("Personas analyzed", analysis["persona_count"])
            st.caption(analysis["score_explanation"])
            if analysis["warnings"]:
                for warning in analysis["warnings"]:
                    st.warning(warning)
            charts = st.columns(2)
            dimensions = list(analysis["distributions"].items())
            for index, (dimension, distribution) in enumerate(dimensions):
                with charts[index % 2]:
                    _render_diversity_chart(dimension, distribution)
            st.markdown("**Suggestions to improve diversity**")
            for suggestion in analysis["suggestions"]:
                st.write(f"- {suggestion}")

    with compare_tab:
        st.subheader("Compare personas")
        if len(users) < 2:
            st.info("At least two personas are needed for comparison.")
        else:
            by_id = {str(persona["user_id"]): persona for persona in users}
            selected_ids = st.multiselect(
                "Choose two or more personas",
                list(by_id),
                format_func=lambda user_id: _persona_label(by_id[user_id]),
                key="compare_personas",
            )
            if len(selected_ids) >= 2:
                selected = [by_id[user_id] for user_id in selected_ids]
                rows = compare_personas(selected)
                labels = [_persona_label(persona) for persona in selected]
                table = pd.DataFrame([
                    {"Attribute": row["attribute"], **dict(zip(labels, row["values"]))}
                    for row in rows
                ])
                differences = [row["attribute"] for row in rows if row["different"]]
                st.dataframe(
                    table.style.apply(
                        lambda row: [
                            "background-color: rgba(106,76,226,0.14); font-weight: 600"
                            if row["Attribute"] in differences else ""
                            for _ in row
                        ],
                        axis=1,
                    ),
                    width="stretch",
                    hide_index=True,
                )
                if differences:
                    st.info("Differences highlighted: " + ", ".join(differences))
                else:
                    st.success("No differences found in the compared attributes.")
            else:
                st.caption("Select at least two personas to display the side-by-side comparison.")

    with export_tab:
        st.subheader("Export personas")
        if not users:
            st.info("There are no personas to export.")
        else:
            by_id = {str(persona["user_id"]): persona for persona in users}
            export_scope = st.radio("Export scope", ["All personas", "Selected personas"], horizontal=True)
            if export_scope == "Selected personas":
                selected_ids = st.multiselect(
                    "Select personas to export",
                    list(by_id),
                    format_func=lambda user_id: _persona_label(by_id[user_id]),
                    key="export_personas",
                )
                to_export = [by_id[user_id] for user_id in selected_ids]
            else:
                to_export = users
            if to_export:
                csv_data = export_personas(to_export, "csv")
                json_data = export_personas(to_export, "json")
                first, second = st.columns(2)
                first.download_button(
                    "Download CSV",
                    data=csv_data,
                    file_name="synthetic_personas.csv",
                    mime="text/csv",
                    width="stretch",
                )
                second.download_button(
                    "Download JSON",
                    data=json_data,
                    file_name="synthetic_personas.json",
                    mime="application/json",
                    width="stretch",
                )
                st.caption(f"Ready to export {len(to_export)} persona(s).")
            else:
                st.info("Select at least one persona to enable downloads.")
