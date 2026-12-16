from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from frontend.components import page_header
from frontend.data import SEGMENTS, OCCUPATIONS, users_frame
from modules.module1 import compare_personas


def render(users: list[dict]) -> None:
    page_header("Persona Directory", "Search, segment and explore the profiles behind your research.", eyebrow="Workspace", badges=("simulated",))
    search_col, occupation_col, segment_col = st.columns([1.5, 1, 1])
    with search_col:
        query = st.text_input("Search personas", placeholder="Name, location, interest…")
    with occupation_col:
        occupation = st.selectbox("Occupation", ["All occupations"] + OCCUPATIONS[1:])
    with segment_col:
        segment = st.selectbox("Customer segment", ["All segments"] + SEGMENTS[1:])

    filtered = users
    if query:
        needle = query.casefold()
        filtered = [
            user for user in filtered
            if needle in " ".join(
                str(user.get(key, "")) for key in ("name", "location", "occupation", "interests")
            ).casefold()
        ]
    if occupation != "All occupations":
        filtered = [user for user in filtered if user.get("occupation") == occupation]
    if segment != "All segments":
        filtered = [user for user in filtered if user.get("customer_segment") == segment]

    st.caption(f"{len(filtered)} of {len(users)} synthetic personas")
    if not filtered:
        st.info("No personas match those filters. Try broadening your search.")
        return

    for start in range(0, len(filtered), 3):
        cards = st.columns(3)
        for col, user in zip(cards, filtered[start:start + 3]):
            interests = "".join(
                f'<span class="tag">{html.escape(str(item))}</span>'
                for item in user.get("interests", [])
            )
            name = html.escape(str(user.get("name", "Synthetic user")))
            occupation = html.escape(str(user.get("occupation", "—")).title())
            location = html.escape(str(user.get("location", "—")))
            user_id = html.escape(str(user.get("user_id", "—")))
            education = html.escape(str(user.get("education", "—")).title())
            income = html.escape(str(user.get("income_range", "—")))
            shopping = html.escape(str(user.get("shopping_preference", "—")))
            behavior = html.escape(str(user.get("behavior", "—")))
            segment = html.escape(str(user.get("customer_segment", "—")))
            with col:
                st.markdown(
                    f"""
                    <div class="card">
                      <div style="display:flex;gap:11px;align-items:center">
                        <div class="avatar">{html.escape(name[:1].upper())}</div>
                        <div><div class="card-title">{name}, {html.escape(str(user.get("age", "—")))}</div>
                        <div class="card-meta" style="margin:2px 0 0">{occupation} · {location}</div>
                        <div class="small-muted">ID · {user_id[:8]}</div></div>
                      </div>
                      <div style="margin:10px 0 8px">{interests}</div>
                      <div class="small-muted">Education <b>{education}</b> &nbsp;·&nbsp;
                      Income <b>{income}</b></div>
                      <div class="small-muted" style="margin-top:7px">Shopping <b>{shopping}</b> ·
                      Behaviour <b>{behavior}</b></div>
                      <div style="margin-top:12px"><span class="badge badge-llm">{segment}</span></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
    with st.expander("View filtered profiles as a research table"):
        st.dataframe(users_frame(filtered), width="stretch", hide_index=True)

    st.divider()
    st.subheader("Compare personas")
    if len(filtered) < 2:
        st.info("At least two matching personas are needed for comparison.")
    else:
        by_id = {str(user["user_id"]): user for user in filtered}
        selected_ids = st.multiselect(
            "Select profiles to compare",
            list(by_id),
            format_func=lambda user_id: (
                f"{by_id[user_id].get('name', 'Synthetic user')} · {user_id[:8]}"
            ),
            key="user_persona_comparison",
        )
        if len(selected_ids) >= 2:
            comparison = compare_personas([by_id[user_id] for user_id in selected_ids])
            labels = [
                f"{by_id[user_id].get('name', 'Synthetic user')} · {user_id[:8]}"
                for user_id in selected_ids
            ]
            table = pd.DataFrame([
                {"Attribute": row["attribute"], **dict(zip(labels, row["values"]))}
                for row in comparison
            ])
            st.dataframe(table, width="stretch", hide_index=True)
        else:
            st.caption("Choose at least two profiles to see their attributes side by side.")
