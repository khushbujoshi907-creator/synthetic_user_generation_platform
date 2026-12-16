from __future__ import annotations

from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.components import badge, chart, colors, empty_state, kpi_row, page_header, section_title
from frontend.data import user_label
from frontend.state import add_artifacts, log_activity
from modules import llm
from modules.interview_service import interview
from modules.text_analytics import analyze_corpus

SURVEY_QUESTIONS = [
    "What do you expect from this product?",
    "How important is affordable pricing?",
    "Would you try AI-powered recommendations?",
    "What would make you trust this brand?",
    "How important is fast delivery to you?",
    "How do you feel about sharing personal data for personalisation?",
    "Would you recommend a product like this to friends?",
]


def _source_badge(source: str) -> str:
    return badge("llm", source) if str(source).startswith("claude") else badge("simulated", "Rule-based")


def _run_tab(users: list[dict]) -> None:
    status = llm.status()
    st.markdown(
        f'<div class="notice">{badge("llm" if status["active"] else "simulated", "Claude available" if status["active"] else "Rule-based engine")}'
        f' {escape(status["label"])}. Answers are memory-aware: earlier answers are recalled for consistency.</div>',
        unsafe_allow_html=True,
    )
    by_id = {u["user_id"]: u for u in users}
    with st.form("interview_form"):
        mode = st.radio("Research format", ["Single question", "Survey"], horizontal=True)
        question = st.text_area("Research question", placeholder="What would make you choose this product?", max_chars=500)
        selected_questions = st.multiselect("Survey questions (used in Survey mode)", SURVEY_QUESTIONS, default=SURVEY_QUESTIONS[:3])
        audience = st.multiselect("Participants", list(by_id), default=list(by_id)[:3], format_func=lambda i: user_label(by_id[i]))
        use_llm = st.toggle("Use Claude when available", value=status["active"],
                            help="Falls back to the rule-based engine automatically if the API is unavailable.")
        submitted = st.form_submit_button("Run interviews", type="primary")
    if not submitted:
        return
    prompts = [question.strip()] if mode == "Single question" else selected_questions
    if not prompts or not prompts[0]:
        st.error("Enter a question (or choose survey questions).")
        return
    if not audience:
        st.error("Select at least one participant.")
        return
    total = len(prompts) * len(audience)
    if use_llm and llm.is_enabled() and total > 40:
        st.warning("Large Claude batches can take a while; consider fewer participants.")
    progress = st.progress(0.0, text="Interviewing…")
    responses = []
    for user_id in audience:
        for prompt in prompts:
            responses.append(interview(by_id[user_id], prompt, use_llm=use_llm))
            progress.progress(len(responses) / total, text=f"Interviewed {len(responses)} / {total}")
    progress.empty()
    add_artifacts("interviews", responses)
    sources = {r["source"] for r in responses}
    log_activity(f"Completed {len(responses)} interview response(s)",
                 f"{len(audience)} participant(s) · {len(prompts)} question(s) · {', '.join(sorted(sources))}")
    st.success(f"Saved {len(responses)} response(s) to the interview log and each user's memory.")
    if any(r.get("memory_recall") for r in responses):
        st.info("Some participants recalled an earlier, similar answer from memory.")
    if not use_llm or all(s == "rule-based" for s in sources):
        if use_llm and status["last_error"]:
            st.caption(f"Claude unavailable ({status['last_error']}); rule-based fallback used.")


def _chat_tab(users: list[dict]) -> None:
    by_id = {u["user_id"]: u for u in users}
    selected = st.selectbox("Chat with", list(by_id), format_func=lambda i: user_label(by_id[i]), key="chat_user")
    use_llm = st.toggle("Use Claude when available", value=llm.status()["active"], key="chat_llm")
    history = st.session_state.setdefault("chat_history", {}).setdefault(selected, [])
    for message in history:
        with st.chat_message(message["role"], avatar=":material/person:" if message["role"] == "user" else ":material/face:"):
            st.markdown(message["content"])
            if message.get("meta"):
                st.markdown(message["meta"], unsafe_allow_html=True)
    prompt = st.chat_input(f"Ask {by_id[selected].get('name')} anything…")
    if prompt:
        response = interview(by_id[selected], prompt, use_llm=use_llm)
        add_artifacts("interviews", [response])
        meta = (f'{_source_badge(response["source"])} {badge("data", response["sentiment"])} '
                f'{badge("data", "memory recall") if response.get("memory_recall") else ""}')
        history.extend([{"role": "user", "content": prompt},
                        {"role": "assistant", "content": response["answer"], "meta": meta}])
        st.rerun()


def _responses_tab(interviews: list[dict]) -> None:
    query = st.text_input("Search interview history", placeholder="Question, response or participant")
    displayed = interviews[-300:]
    if query:
        needle = query.casefold()
        displayed = [r for r in displayed if needle in " ".join(
            str(r.get(k, "")) for k in ("user_name", "question", "answer", "reasoning")).casefold()]
    st.caption(f"Showing {len(displayed)} of {len(interviews)} responses")
    if not displayed:
        st.info("No responses match your search.")
        return
    export = pd.DataFrame(displayed).drop(columns=["artifact_id"], errors="ignore")
    st.download_button("Export responses (CSV)", export.to_csv(index=False).encode("utf-8"),
                       "synthetic_interview_responses.csv", "text/csv")
    for response in reversed(displayed[-25:]):
        with st.container(border=True):
            st.markdown(
                f'<div class="bubble-who">{escape(str(response.get("user_name", "Synthetic user")))} '
                f'{_source_badge(response.get("source", "rule-based"))} '
                f'<span class="badge badge-neutral">{escape(str(response.get("confidence_score", "—")))}% confidence</span></div>',
                unsafe_allow_html=True,
            )
            st.markdown(f"**Q.** {response.get('question', '')}")
            st.write(response.get("answer", ""))
            with st.expander("Reasoning"):
                st.write(response.get("reasoning", ""))
                if response.get("confidence_basis"):
                    st.caption(f"Confidence basis: {response['confidence_basis']}")


def _analysis_tab(interviews: list[dict]) -> None:
    if len(interviews) < 3:
        st.info("At least three responses are needed for text analytics.")
        return
    corpus = analyze_corpus(interviews[-500:])
    distribution = corpus["sentiment_distribution"]
    kpi_row([
        ("Responses analysed", f"{corpus['responses']:,}", "chat", "Most recent 500"),
        ("Average sentiment", f"{corpus['average_sentiment']:+.2f}", "trend", "Lexicon polarity, −1 to +1"),
        ("Negative share", f"{distribution.get('Negative', 0) / corpus['responses']:.0%}", "alert", "Responses scored negative"),
        ("Pain points found", f"{sum(p['mentions'] for p in corpus['top_pain_points']):,}", "target", "Friction sentences detected"),
    ])
    st.write("")
    left, right = st.columns(2)
    with left, st.container(border=True):
        section_title("Sentiment distribution")
        frame = pd.DataFrame([{"Sentiment": k, "Responses": distribution.get(k, 0)} for k in ("Positive", "Neutral", "Negative")])
        palette = colors()
        figure = px.bar(frame, x="Sentiment", y="Responses", text="Responses", color="Sentiment",
                        color_discrete_map={"Positive": palette[3], "Neutral": palette[2], "Negative": palette[7]})
        figure.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False)
        figure.update_layout(showlegend=False, xaxis_title=None)
        chart(figure, 300, key="sent_dist")
    with right, st.container(border=True):
        section_title("Top themes (TF-IDF)", "Weighted keywords across responses")
        themes = pd.DataFrame(corpus["themes"])
        if not themes.empty:
            figure = px.bar(themes.sort_values("weight"), x="weight", y="theme", orientation="h",
                            color_discrete_sequence=colors()[:1], hover_data=["mentions"])
            figure.update_traces(marker_cornerradius=4)
            figure.update_layout(xaxis_title="TF-IDF weight", yaxis_title=None)
            chart(figure, 300, key="themes")
    if corpus["top_pain_points"]:
        section_title("Pain points", "Sentences with friction or blocker cues")
        st.dataframe(pd.DataFrame(corpus["top_pain_points"]), width="stretch", hide_index=True)
    frame = pd.DataFrame(interviews[-500:])
    if "question" in frame:
        section_title("Compare participants on one question")
        question = st.selectbox("Question", sorted(frame["question"].dropna().unique()))
        matched = frame[frame["question"] == question]
        st.dataframe(matched[[c for c in ("user_name", "answer", "confidence_score", "source") if c in matched]],
                     width="stretch", hide_index=True)


def render(users: list[dict], interviews: list[dict], activities: list[dict]) -> None:
    page_header(
        "AI Interviews",
        "Interview synthetic users individually, by survey or in live chat. Responses use Claude when "
        "available and the persona-conditioned rule engine otherwise; every answer is stored in memory.",
        eyebrow="Understand", badges=("llm", "simulated"),
    )
    if not users:
        empty_state("No participants", "Generate synthetic users before running interviews.", "chat")
        return
    run_tab, chat_tab, responses_tab, analysis_tab = st.tabs(["Run interviews", "Live chat", "Responses", "Text analytics"])
    with run_tab:
        _run_tab(users)
    with chat_tab:
        _chat_tab(users)
    with responses_tab:
        _responses_tab(st.session_state["interviews"])
    with analysis_tab:
        _analysis_tab(st.session_state["interviews"])
