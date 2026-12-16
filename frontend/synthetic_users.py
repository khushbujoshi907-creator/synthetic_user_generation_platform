"""Synthetic Users: generate, browse, edit and delete workspace users."""

from __future__ import annotations

from html import escape

import streamlit as st

from frontend.components import empty_state, page_header, section_title
from frontend.data import OCCUPATIONS, SEGMENTS, generate_synthetic_users, user_label, users_frame
from frontend.state import add_users, delete_users, log_activity, update_user
from modules.module1 import EDUCATION_LEVELS, INCOME_RANGES, SHOPPING_PREFERENCES, create_custom_persona
from modules.module2 import generate_behavior
from modules.module4 import generate_psychology
from modules.module6 import test_features


def _filter(users, query, occupation, segment):
    filtered = users
    if query:
        needle = query.casefold()
        filtered = [u for u in filtered if needle in " ".join(
            str(u.get(k, "")) for k in ("name", "location", "occupation", "interests")).casefold()]
    if occupation != "All occupations":
        filtered = [u for u in filtered if u.get("occupation") == occupation]
    if segment != "All segments":
        filtered = [u for u in filtered if u.get("customer_segment") == segment]
    return filtered


def _card(user) -> str:
    psychology = user.get("psychology") or {}
    tags = "".join(f'<span class="tag">{escape(str(i))}</span>' for i in user.get("interests", []))
    name = escape(str(user.get("name", "Synthetic user")))
    return (
        f'<div class="card"><div class="row"><div class="avatar">{name[:1]}</div><div>'
        f'<div class="card-title">{name}, {escape(str(user.get("age", "—")))}</div>'
        f'<div class="card-meta" style="margin:2px 0 0">{escape(str(user.get("occupation", "—")).title())} · '
        f'{escape(str(user.get("location", "—")))}</div></div></div>'
        f'<div style="margin:10px 0 6px">{tags}</div>'
        f'<div class="kv"><span>Segment</span><strong>{escape(str(user.get("customer_segment", "—")))}</strong></div>'
        f'<div class="kv"><span>Behaviour</span><strong>{escape(str(user.get("behavior", "—")))}</strong></div>'
        f'<div class="kv"><span>Motivation</span><strong>{escape(str(psychology.get("purchase_motivation", "—")))}</strong></div>'
        f'</div>'
    )


def render() -> None:
    page_header(
        "Synthetic Users",
        "Generate cohorts through the full pipeline: persona, behaviour, psychometrics, interview and "
        "product evaluation. Every user is persisted to SQLite.",
        eyebrow="Workspace", badges=("simulated",),
    )
    users = st.session_state["users"]

    with st.form("generate_users_form"):
        question = st.text_area("Research question", value="What would make this product valuable to you?", max_chars=500)
        first, second, third = st.columns(3)
        with first:
            count = st.slider("Number of synthetic users", 1, 100, 12)
            occupation = st.selectbox("Occupation", OCCUPATIONS)
        with second:
            age_range = st.slider("Age range", 18, 100, (22, 55))
            segment = st.selectbox("Customer segment", SEGMENTS,
                                   help="Income is sampled consistently with the chosen segment.")
        with third:
            use_seed = st.checkbox("Reproducible (fixed seed)")
            seed = st.number_input("Seed", min_value=0, max_value=10_000_000, value=42, step=1, disabled=not use_seed)
        submitted = st.form_submit_button("Generate synthetic users", type="primary")
    if submitted:
        if not question.strip():
            st.error("Add a research question before generating profiles.")
        else:
            try:
                with st.spinner(f"Generating {count} users…"):
                    generated = generate_synthetic_users(count, question.strip(), occupation, age_range, segment,
                                                         seed=int(seed) if use_seed else None)
                add_users(generated, f"Generator · {question.strip()[:80]}")
                st.success(f"Generated and saved {len(generated)} synthetic user(s).")
                users = st.session_state["users"]
            except ValueError as error:
                st.error(str(error))

    if not users:
        empty_state("No synthetic users yet", "Use the form above to generate your first cohort.", "users")
        return

    st.divider()
    section_title("User directory", f"{len(users):,} synthetic users in this workspace")
    search_col, occupation_col, segment_col = st.columns([1.5, 1, 1])
    with search_col:
        query = st.text_input("Search users", placeholder="Name, location, occupation or interest")
    with occupation_col:
        occupation_filter = st.selectbox("Filter occupation", ["All occupations"] + OCCUPATIONS[1:])
    with segment_col:
        segment_filter = st.selectbox("Filter segment", ["All segments"] + SEGMENTS[1:])
    filtered = _filter(users, query, occupation_filter, segment_filter)
    page_size = 12
    pages = max(1, (len(filtered) + page_size - 1) // page_size)
    page = st.number_input("Page", 1, pages, 1, help=f"{pages} page(s)") if pages > 1 else 1
    shown = filtered[(page - 1) * page_size: page * page_size]
    st.caption(f"Showing {len(shown)} of {len(filtered)} matching users")
    for start in range(0, len(shown), 3):
        for column, user in zip(st.columns(3), shown[start:start + 3]):
            column.markdown(_card(user), unsafe_allow_html=True)
    if not filtered:
        st.info("No synthetic users match those filters.")
    with st.expander("View matching users as a table"):
        st.dataframe(users_frame(filtered), width="stretch", hide_index=True)

    st.divider()
    edit_tab, delete_tab = st.tabs(["Edit a user", "Delete users"])
    by_id = {str(u["user_id"]): u for u in users}
    with edit_tab:
        selected_id = st.selectbox("Choose a profile to edit", list(by_id), format_func=lambda i: user_label(by_id[i]))
        selected = by_id[selected_id]
        with st.form("edit_synthetic_user_form"):
            first, second = st.columns(2)
            with first:
                name = st.text_input("Name", value=str(selected.get("name", "")), max_chars=80)
                age = st.number_input("Age", 18, 100, int(selected.get("age", 30)))
                occupation_value = st.text_input("Occupation", value=str(selected.get("occupation", "")), max_chars=100)
                education = st.selectbox("Education", EDUCATION_LEVELS,
                                         index=EDUCATION_LEVELS.index(selected["education"]) if selected.get("education") in EDUCATION_LEVELS else 0)
            with second:
                location = st.text_input("Location", value=str(selected.get("location", "")), max_chars=100)
                income = st.selectbox("Income range", INCOME_RANGES,
                                      index=INCOME_RANGES.index(selected["income_range"]) if selected.get("income_range") in INCOME_RANGES else 0)
                interests = st.text_input("Interests (comma-separated)", value=", ".join(map(str, selected.get("interests", []))))
                shopping = st.selectbox("Shopping preference", SHOPPING_PREFERENCES,
                                        index=SHOPPING_PREFERENCES.index(selected["shopping_preference"]) if selected.get("shopping_preference") in SHOPPING_PREFERENCES else 0)
            recompute = st.checkbox("Recompute psychological profile from the edited attributes", value=True)
            save = st.form_submit_button("Save profile changes", type="primary")
        if save:
            try:
                edited = create_custom_persona(name, int(age), occupation_value, education, location, income, interests, shopping)
                edited["user_id"] = selected_id
                generate_behavior(edited)
                edited["psychology"] = generate_psychology(edited) if recompute else selected.get("psychology", {})
                edited["interview"] = selected.get("interview", {})
                edited["feature_ratings"] = test_features(edited)
                edited["created_at"] = selected.get("created_at")
                update_user(edited)
                log_activity(f"Updated profile · {name.strip()}", f"ID preserved · {selected_id[:8]}")
                st.success(f"Saved changes for {name.strip()}. Behaviour and feature ratings were recomputed.")
            except ValueError as error:
                st.error(str(error))
    with delete_tab:
        to_delete = st.multiselect("Users to delete", list(by_id), format_func=lambda i: user_label(by_id[i]))
        confirm = st.checkbox("I understand this permanently deletes these users, their memory and their artifacts.")
        if st.button("Delete selected users", disabled=not (to_delete and confirm)):
            deleted = delete_users(to_delete)
            st.success(f"Deleted {deleted} user(s).")
            st.rerun()
