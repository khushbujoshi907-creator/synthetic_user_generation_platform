from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.components import chart, colors, empty_state, kpi_row, page_header, section_title
from frontend.data import user_label
from frontend.state import log_activity
from modules.interview_service import memory_profile
from modules.module3 import UserMemory


def render(users: list[dict]) -> None:
    page_header(
        "User Memory",
        "Each synthetic user has a persistent SQLite memory of everything they have said. Interviews recall "
        "it for consistency and personalisation; here you can analyse, search and manage it.",
        eyebrow="Understand", badges=("data",),
    )
    if not users:
        empty_state("No users yet", "Generate synthetic users to view their memory.", "db")
        return
    by_id = {u["user_id"]: u for u in users}
    selected_id = st.selectbox("Synthetic user", list(by_id), format_func=lambda i: user_label(by_id[i]))
    user = by_id[selected_id]
    memory = UserMemory(user_id=selected_id)
    records = memory.show_memory()
    profile = memory_profile(selected_id)

    kpi_row([
        ("Stored memories", f"{profile['records']:,}", "db", "Question–answer pairs in SQLite"),
        ("Topics covered", f"{len(profile['topics'])}", "target", ", ".join(list(profile["topics"])[:3]) or "None yet"),
        ("Average sentiment", f"{profile['average_sentiment']:+.2f}", "trend", "Across this user's answers"),
        ("Last interaction", pd.to_datetime(profile["last_seen"]).strftime("%b %d, %H:%M") if profile["last_seen"] else "—",
         "chat", "UTC timestamp of latest memory"),
    ])
    st.write("")
    if records:
        left, right = st.columns(2)
        with left, st.container(border=True):
            section_title("Topics discussed", "Detected from each stored question")
            topics = pd.DataFrame(profile["topics"].items(), columns=["Topic", "Memories"]).sort_values("Memories")
            figure = px.bar(topics, x="Memories", y="Topic", orientation="h", text="Memories",
                            color_discrete_sequence=colors()[:1])
            figure.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False)
            figure.update_layout(yaxis_title=None)
            chart(figure, 260, key="mem_topics")
        with right, st.container(border=True):
            section_title("Sentiment over time", "Polarity of each stored answer")
            trend = pd.DataFrame(profile["sentiment_trend"])
            trend["created_at"] = pd.to_datetime(trend["created_at"], utc=True)
            figure = px.line(trend, x="created_at", y="sentiment", markers=True, hover_data=["topic"],
                             color_discrete_sequence=colors()[:1])
            figure.update_traces(line_width=2, marker_size=8)
            figure.update_layout(yaxis=dict(range=[-1.05, 1.05], title="Sentiment"), xaxis_title=None)
            chart(figure, 260, key="mem_trend")

    search = st.text_input("Search this user's memory", placeholder="Keyword in question or answer")
    shown = [r for r in records if not search or search.casefold() in f"{r['questions']} {r['answer']}".casefold()]
    section_title(f"Conversation history · {len(shown)} shown / {len(records)} saved")
    if shown:
        for record in reversed(shown[-50:]):
            with st.container(border=True):
                st.caption(record["created_at"])
                st.markdown(f"**Q.** {record['questions']}")
                st.write(record["answer"])
    else:
        st.info("No matching memories." if search else "No memories yet. Run an interview to create some.")

    st.divider()
    section_title("Clear memory")
    confirmed = st.checkbox(f"I understand this permanently deletes {len(records)} record(s) for {user.get('name')}.",
                            key=f"confirm_clear_{selected_id}")
    if st.button("Clear this user's memory", disabled=not confirmed or not records):
        memory.clear_memory()
        log_activity(f"Cleared memory · {user.get('name')}", f"{len(records)} record(s) removed")
        st.success(f"Cleared {len(records)} memory record(s).")
        st.rerun()
