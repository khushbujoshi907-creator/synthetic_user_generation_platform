from __future__ import annotations

import json

import streamlit as st

from frontend.components import badge, empty_state, insight_card, kpi_row, page_header, section_title
from modules import llm
from modules.insights import generate_insights


def current_insights() -> list[dict]:
    s = st.session_state
    return generate_insights(s["users"], s["interviews"], s["funnel_runs"], s["experiments"],
                             s["pricing_studies"], s["focus_groups"], s["ml_runs"])


def insights_markdown(items: list[dict]) -> str:
    lines = ["# Synthetic research insights", "",
             "_Generated from simulated data. Validate with real users before acting._", ""]
    for index, item in enumerate(items, 1):
        lines += [f"## {index}. {item['title']} ({item['type']})", item["detail"], "",
                  f"- **Evidence:** {item['metric']} ({item['source']})",
                  f"- **Recommendation:** {item['recommendation']}", ""]
    return "\n".join(lines)


def render() -> None:
    page_header(
        "Insights & Actions",
        "An automated analyst that scans every persisted experiment (interviews, funnels, concept tests, "
        "pricing, focus groups and ML models) and turns them into ranked, evidence-backed recommendations.",
        eyebrow="Intelligence", badges=("data", "stat"),
    )
    if not st.session_state["users"]:
        empty_state("Nothing to analyse yet", "Generate users and run experiments to produce insights.", "bulb")
        return
    items = current_insights()
    kpi_row([
        ("Insights", str(len(items)), "bulb", "Ranked by priority"),
        ("Opportunities", str(sum(i["type"] == "opportunity" for i in items)), "trend", "Things to amplify"),
        ("Risks", str(sum(i["type"] == "risk" for i in items)), "alert", "Things to fix"),
        ("Data sources", str(len({i["source"] for i in items})), "db", "Modules contributing evidence"),
    ])
    st.write("")
    left, right = st.columns([1.6, 1])
    with left:
        kinds = st.segmented_control("Show", ["All", "Opportunities", "Risks", "Info"], default="All")
        mapping = {"Opportunities": "opportunity", "Risks": "risk", "Info": "info"}
        shown = [i for i in items if kinds in (None, "All") or i["type"] == mapping[kinds]]
        for item in shown:
            insight_card(item)
        if not shown:
            st.caption("No insights of this type yet. Run more experiments.")
    with right, st.container(border=True):
        section_title("Executive summary")
        status = llm.status()
        if st.button("Generate executive summary", type="primary", width="stretch"):
            text = llm.summarize("insights", json.dumps(items[:12], ensure_ascii=False),
                                 "Write a 120-word executive summary for a product leader, then 3 prioritised next "
                                 "steps as a numbered list.") if status["active"] else None
            if text:
                st.session_state["exec_summary"] = (text, "claude")
            else:
                top = items[:3]
                summary = ("Top findings: " + "; ".join(i["title"] for i in top) + ". Next steps: "
                           + " ".join(f"({n}) {i['recommendation']}" for n, i in enumerate(top, 1)))
                st.session_state["exec_summary"] = (summary, "template")
        if "exec_summary" in st.session_state:
            text, source = st.session_state["exec_summary"]
            st.markdown(badge("llm" if source == "claude" else "simulated",
                              "Written by Claude" if source == "claude" else "Template summary"), unsafe_allow_html=True)
            st.write(text)
        else:
            st.caption("Uses Claude when available, otherwise a deterministic template.")
        st.download_button("Download insights (Markdown)", insights_markdown(items).encode("utf-8"),
                           "synthetic_research_insights.md", "text/markdown", width="stretch")
