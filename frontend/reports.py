from __future__ import annotations

from html import escape
from io import BytesIO

import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from frontend.components import empty_state, insight_card, page_header
from frontend.insights_page import current_insights, insights_markdown
from frontend.data import feature_frame


def _build_pdf(
    users: list[dict],
    interviews: list[dict],
    journeys: list[dict],
    multi_agent_runs: list[dict],
    features: pd.DataFrame,
) -> bytes:
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Synthetic User Research Platform Summary",
        author="Synthetic User Research Platform",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ResearchTitle",
        parent=styles["Title"],
        textColor=colors.HexColor("#1b1830"),
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="ResearchBody",
        parent=styles["BodyText"],
        textColor=colors.HexColor("#5f5b78"),
        fontName="Helvetica",
        fontSize=9,
        leading=14,
    ))

    average_rating = float(features["rating"].mean()) if not features.empty else 0.0
    story = [
        Paragraph("Synthetic User Research Summary", styles["ResearchTitle"]),
        Paragraph(
            "Synthetic User Research Platform · Results are generated from virtual user profiles "
            "and must not be interpreted as observed customer research.",
            styles["ResearchBody"],
        ),
        Spacer(1, 8 * mm),
        Paragraph(
            f"<b>Profiles:</b> {len(users)} &nbsp;&nbsp; "
            f"<b>Interview responses:</b> {len(interviews)} &nbsp;&nbsp; "
            f"<b>Average feature rating:</b> {average_rating:.2f}/5",
            styles["BodyText"],
        ),
        Paragraph(
            f"<b>Journey simulations:</b> {len(journeys)} &nbsp;&nbsp; "
            f"<b>Multi-agent simulations:</b> {len(multi_agent_runs)}",
            styles["BodyText"],
        ),
        Spacer(1, 6 * mm),
        Paragraph("Feature evaluation summary", styles["Heading2"]),
    ]

    if not features.empty:
        feature_summary = features.groupby("feature", as_index=False).agg(
            average_rating=("rating", "mean"),
            responses=("rating", "count"),
        ).sort_values("average_rating", ascending=False)
        table_data = [["Feature", "Average rating", "Responses"]]
        table_data.extend([
            [
                Paragraph(escape(str(row.feature)), styles["BodyText"]),
                f"{row.average_rating:.2f} / 5",
                str(int(row.responses)),
            ]
            for row in feature_summary.itertuples(index=False)
        ])
        table = Table(table_data, colWidths=[90 * mm, 45 * mm, 35 * mm], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#efebfd")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1b1830")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#e3e0f0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("No feature evaluations are available.", styles["ResearchBody"]))

    story.extend(_extra_sections(styles))
    document.build(story)
    return output.getvalue()


def _simple_table(rows: list[list[str]], widths: list[float]) -> Table:
    table = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#efebfd")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#e3e0f0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _extra_sections(styles) -> list:
    """Insights, experiments and ML evaluation pulled from the persisted workspace."""
    state = st.session_state
    body = styles["ResearchBody"]
    cell = lambda text: Paragraph(escape(str(text)), body)  # noqa: E731
    out: list = []
    insights = current_insights()
    if insights:
        out += [Spacer(1, 6 * mm), Paragraph("Automated insights &amp; recommendations", styles["Heading2"])]
        rows = [["Type", "Insight", "Evidence", "Recommendation"]]
        rows += [[item["type"].title(), cell(item["title"] + ". " + item["detail"]), cell(item["metric"]),
                  cell(item["recommendation"])] for item in insights[:10]]
        out.append(_simple_table(rows, [20, 62, 30, 62]))
    funnels = state.get("funnel_runs") or []
    if funnels:
        result = funnels[-1]["result"]
        out += [Spacer(1, 6 * mm), Paragraph(f"Journey funnel · {escape(result['scenario']['name'])} "
                                             f"({result['conversion_rate']:.1%} simulated conversion)", styles["Heading2"])]
        rows = [["Step", "Sessions entered", "Dropped", "Drop-off rate"]]
        rows += [[row["step"], f"{row['entered']:,}", f"{row['dropped']:,}", f"{row['drop_off_rate']:.1%}"] for row in result["funnel"]]
        out.append(_simple_table(rows, [60, 40, 35, 35]))
    experiments = state.get("experiments") or []
    if experiments:
        out += [Spacer(1, 6 * mm), Paragraph("A/B concept tests (paired t-test)", styles["Heading2"])]
        rows = [["Concept A", "Concept B", "Mean A / B", "p-value", "Effect d_z", "Winner"]]
        rows += [[cell(e["concept_a"]["name"]), cell(e["concept_b"]["name"]), f"{e['mean_a']:.1f} / {e['mean_b']:.1f}",
                  f"{e['p_value']:.2g}", f"{e['cohens_dz']:+.2f}", cell(e["winner"])] for e in experiments[-5:]]
        out.append(_simple_table(rows, [32, 32, 28, 22, 22, 38]))
    pricing = state.get("pricing_studies") or []
    if pricing:
        study = pricing[-1]
        points = study["price_points"]
        out += [Spacer(1, 6 * mm), Paragraph("Van Westendorp pricing study", styles["Heading2"])]
        out.append(_simple_table([["Metric", "Price"]] + [[name.replace("_", " ").title(), f"{value:,.0f}" if value else "n/a"]
                                                          for name, value in points.items()], [90, 60]))
    groups = state.get("focus_groups") or []
    if groups:
        summary = groups[-1]["summary"]
        out += [Spacer(1, 6 * mm), Paragraph(f"Multi-agent focus group · {escape(groups[-1]['concept']['name'])}", styles["Heading2"]),
                Paragraph(escape(summary["narrative"]), body)]
    model = next((r for r in reversed(state.get("ml_runs") or []) if r.get("model_type") == "conversion_propensity"), None)
    if model:
        m = model["metrics"]
        out += [Spacer(1, 6 * mm), Paragraph("Trained ML model · conversion propensity", styles["Heading2"]),
                Paragraph(escape(f"{model['selected_model']} trained on {model['training_population']} synthetic personas. "
                                 f"Hold-out ROC-AUC {m['roc_auc']:.3f} (oracle ceiling {m['oracle_auc']:.3f}), accuracy "
                                 f"{m['accuracy']:.1%} vs baseline {m['baseline_accuracy']:.1%}. Top drivers: "
                                 + ", ".join(f['feature'] for f in model['feature_importance'][:4]) + ". "
                                 + model["disclaimer"]), body)]
    return out


def render(
    users: list[dict],
    interviews: list[dict],
    journeys: list[dict],
    multi_agent_runs: list[dict],
) -> None:
    page_header(
        "Reports",
        "Review research summaries and export a PDF report built from your persisted workspace: personas, "
        "interviews, experiments, funnels, focus groups, ML evaluation and automated recommendations.",
        eyebrow="Deliver", badges=("data", "ml", "simulated"),
    )
    if not users:
        empty_state("Nothing to report", "Generate synthetic users before building a research report.", "report")
        return

    features = feature_frame(users)
    average_rating = float(features["rating"].mean()) if not features.empty else 0.0
    feature_summary = (
        features.groupby("feature")["rating"].mean().sort_values(ascending=False)
        if not features.empty else pd.Series(dtype=float)
    )
    top_feature = feature_summary.index[0] if not feature_summary.empty else "No feature ratings yet"
    users_frame = pd.DataFrame([{
        "user_id": user.get("user_id"),
        "name": user.get("name"),
        "age": user.get("age"),
        "occupation": user.get("occupation"),
        "education": user.get("education"),
        "location": user.get("location"),
        "income_range": user.get("income_range"),
        "interests": ", ".join(user.get("interests", [])),
        "shopping_preference": user.get("shopping_preference"),
        "customer_segment": user.get("customer_segment"),
        "behavior": user.get("behavior"),
    } for user in users])
    metric_cols = st.columns(5)
    for column, label, value in zip(
        metric_cols,
        ("Synthetic users", "Interview responses", "Journey runs", "Role-based runs", "Average feature rating"),
        (len(users), len(interviews), len(journeys), len(multi_agent_runs), f"{average_rating:.1f}/5"),
    ):
        column.metric(label, value)

    st.markdown(
        f'<div class="insight-box"><strong>Session summary</strong> · '
        f'Highest-rated simulated feature: <b>{escape(str(top_feature))}</b> '
        f'({average_rating:.1f}/5). Treat these results as research hypotheses, not observed customer findings.</div>',
        unsafe_allow_html=True,
    )
    insights_tab, persona_tab, interview_tab, product_tab, export_tab = st.tabs(
        ["Insights", "Persona report", "Interview report", "Product & journey reports", "Export"]
    )
    with insights_tab:
        items = current_insights()
        for item in items[:8]:
            insight_card(item)
        if items:
            st.download_button("Download insights (Markdown)", insights_markdown(items).encode("utf-8"),
                               "synthetic_research_insights.md", "text/markdown")

    with persona_tab:
        st.subheader("Synthetic persona report")
        st.dataframe(users_frame, width="stretch", hide_index=True)

    with interview_tab:
        st.subheader("Interview response report")
        if interviews:
            interview_frame = pd.DataFrame([{
                "Participant": item.get("user_name", "Synthetic user"),
                "User ID": item.get("user_id"),
                "Question": item.get("question"),
                "Simulated answer": item.get("answer"),
                "Reasoning": item.get("reasoning"),
                "Confidence": item.get("confidence_score"),
                "Created at": item.get("created_at"),
            } for item in interviews])
            st.dataframe(interview_frame, width="stretch", hide_index=True)
            st.download_button(
                "Download interview report CSV",
                data=interview_frame.to_csv(index=False).encode("utf-8"),
                file_name="synthetic_interview_report.csv",
                mime="text/csv",
            )
        else:
            st.info("Interview report content will appear after responses are generated.")

    with product_tab:
        st.subheader("Product feature report")
        if features.empty:
            st.info("Product evaluation data is not available yet.")
        else:
            st.dataframe(
                features.groupby("feature", as_index=False).agg(
                    average_rating=("rating", "mean"),
                    responses=("rating", "count"),
                ).sort_values("average_rating", ascending=False),
                width="stretch",
                hide_index=True,
            )
        st.subheader("Journey report")
        if journeys:
            journey_frame = pd.DataFrame([{
                "Participant": item.get("user_name"),
                "Budget scenario": item.get("budget"),
                "Journey steps": " → ".join(item.get("steps", [])),
                "Created at": item.get("created_at"),
            } for item in journeys])
            st.dataframe(journey_frame, width="stretch", hide_index=True)
        else:
            st.info("No journey simulations are available in this session.")
        if multi_agent_runs:
            st.subheader("Role-based simulation report")
            run_frame = pd.DataFrame([{
                "Participant": item.get("user_name"),
                "Research question": item.get("research_question"),
                "Simulated response": item.get("simulation_result", {}).get("answer"),
                "Confidence": item.get("simulation_result", {}).get("confidence_score"),
                "Research hypothesis": "; ".join(item.get("final_research_insights", [])),
            } for item in multi_agent_runs])
            st.dataframe(run_frame, width="stretch", hide_index=True)

    with export_tab:
        st.subheader("Export research data")
        csv_col, feature_col = st.columns(2)
        with csv_col:
            st.download_button(
                "Download synthetic user data CSV",
                data=users_frame.to_csv(index=False).encode("utf-8"),
                file_name="synthetic_users.csv",
                mime="text/csv",
                type="primary",
            )
        with feature_col:
            st.download_button(
                "Download feature evaluations CSV",
                data=features.to_csv(index=False).encode("utf-8"),
                file_name="feature_evaluations.csv",
                mime="text/csv",
            )

        if st.button("Generate PDF research report", type="primary"):
            st.session_state["research_report_pdf"] = _build_pdf(
                users, interviews, journeys, multi_agent_runs, features,
            )
        if "research_report_pdf" in st.session_state:
            st.download_button(
                "Download PDF research report",
                data=st.session_state["research_report_pdf"],
                file_name="synthetic_user_research_report.pdf",
                mime="application/pdf",
            )
