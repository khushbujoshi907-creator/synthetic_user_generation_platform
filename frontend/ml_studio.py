from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.components import SEQUENTIAL, chart, colors, empty_state, kpi_row, notice, page_header, section_title, theme
from frontend.state import add_artifact, log_activity, update_user
from modules.ml_models import load_conversion_model, predict_conversion, segment_users, train_conversion_model
from modules.module1 import EDUCATION_LEVELS, INCOME_RANGES, INTERESTS, LOCATIONS, OCCUPATIONS, SHOPPING_PREFERENCES, create_custom_persona
from modules.pipeline import enrich_persona

SYMBOLS = ["circle", "diamond", "square", "triangle-up", "x"]


def _bundle():
    if "conversion_bundle" not in st.session_state:
        st.session_state["conversion_bundle"] = load_conversion_model()
    return st.session_state["conversion_bundle"]


def _segmentation_tab(users: list[dict]) -> None:
    notice("Unsupervised KMeans on 13 standardised features (age, income, Big Five, consumer traits). "
           "k is chosen by silhouette score unless fixed.", "ml")
    if len(users) < 6:
        empty_state("Not enough users", "At least 6 users are needed for segmentation.", "brain")
        return
    c1, c2 = st.columns([1, 2])
    with c1:
        auto = st.checkbox("Choose k automatically", value=True)
        k = st.slider("Number of segments (k)", 2, min(5, len(users) - 1), 3, disabled=auto)
        if st.button("Run segmentation", type="primary"):
            try:
                result = segment_users(users, None if auto else k)
            except ValueError as error:
                st.error(str(error))
            else:
                add_artifact("ml_runs", {**result, "model_type": "segmentation"})
                log_activity("Ran ML segmentation", f"k = {result['k']} · silhouette {result['silhouette']:.2f}")
    runs = [r for r in st.session_state["ml_runs"] if r.get("model_type") == "segmentation"]
    if not runs:
        with c2:
            st.caption("Run segmentation to discover data-driven customer segments.")
        return
    result = runs[-1]
    with c2:
        kpi_row([
            ("Segments found", str(result["k"]), "target", "Selected by silhouette" if len(result["silhouette_by_k"]) > 1 else "Fixed k"),
            ("Silhouette", f"{result['silhouette']:.3f}", "brain", ">0.25 indicates meaningful structure"),
            ("PCA variance", f"{sum(result['explained_variance']):.0%}", "flow", "Explained by the 2-D projection"),
        ])
    names = {u["user_id"]: u.get("name") for u in users}
    points = pd.DataFrame(result["assignments"])
    points["name"] = points["user_id"].map(names)
    left, right = st.columns([1.4, 1])
    with left, st.container(border=True):
        section_title("Segment map (PCA projection)", "Colour and marker shape both encode the segment")
        figure = px.scatter(points, x="pc1", y="pc2", color="segment_name", symbol="segment_name",
                            symbol_sequence=SYMBOLS, hover_data=["name"], color_discrete_sequence=colors(),
                            labels={"pc1": "Principal component 1", "pc2": "Principal component 2", "segment_name": "Segment"})
        figure.update_traces(marker=dict(size=11, line=dict(width=1.5, color="rgba(255,255,255,.8)")))
        figure.update_layout(legend=dict(orientation="h", y=-0.18))
        chart(figure, 420, key="seg_map")
    with right, st.container(border=True):
        section_title("Model selection", "Silhouette score by k")
        sil = pd.DataFrame(result["silhouette_by_k"].items(), columns=["k", "Silhouette"])
        figure = px.bar(sil, x="k", y="Silhouette", text=sil["Silhouette"].map(lambda v: f"{v:.2f}"),
                        color_discrete_sequence=colors()[:1])
        figure.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False)
        chart(figure, 200, key="sil")
        for profile in result["profiles"]:
            traits = ", ".join(f"{f['feature']} {f['z_score']:+.1f}σ" for f in profile["distinctive_features"][:3])
            st.markdown(f"**{profile['name']}** · {profile['size']} users ({profile['share']:.0%})  \n"
                        f"<span class='small-muted'>{traits}</span>", unsafe_allow_html=True)
    if st.button("Save segments to user profiles"):
        mapping = {a["user_id"]: a["segment_name"] for a in result["assignments"]}
        for user in users:
            if user["user_id"] in mapping:
                user["ml_segment"] = mapping[user["user_id"]]
                update_user(user)
        log_activity("Saved ML segments to profiles", f"{len(mapping)} users labelled")
        st.success("Each user now carries an `ml_segment` label.")


def _model_tab() -> None:
    notice("Supervised model trained on a fresh synthetic population. Labels come from 30 simulated journeys per "
           "persona; three algorithms are compared by 5-fold cross-validated ROC-AUC and the best is evaluated on a "
           "25% hold-out set. It learns the simulator, not real customers.", "ml")
    c1, c2 = st.columns([1, 2.2])
    with c1:
        size = st.select_slider("Training population", [400, 800, 1200, 2000], value=800)
        seed = st.number_input("Random seed", 0, 100_000, 7)
        if st.button("Train conversion model", type="primary"):
            with st.spinner("Generating population, simulating journeys, cross-validating 3 models…"):
                bundle = train_conversion_model(size=size, seed=int(seed))
            st.session_state["conversion_bundle"] = bundle
            add_artifact("ml_runs", bundle["metadata"])
            log_activity("Trained conversion model",
                         f"{bundle['metadata']['selected_model']} · hold-out AUC {bundle['metadata']['metrics']['roc_auc']:.3f}")
    bundle = _bundle()
    if not bundle:
        with c2:
            empty_state("No trained model", "Train the conversion-propensity model to see its evaluation.", "brain")
        return
    meta = bundle["metadata"]
    m = meta["metrics"]
    with c2:
        kpi_row([
            ("Hold-out ROC-AUC", f"{m['roc_auc']:.3f}", "brain", f"Oracle ceiling {m['oracle_auc']:.3f}"),
            ("Accuracy", f"{m['accuracy']:.1%}", "target", f"Majority baseline {m['baseline_accuracy']:.1%}"),
            ("F1 score", f"{m['f1']:.3f}", "star", f"Precision {m['precision']:.2f} · recall {m['recall']:.2f}"),
            ("Selected model", meta["selected_model"], "spark", f"{meta['train_rows']} train / {meta['test_rows']} test"),
        ])
        st.caption(meta["label_source"] + ". The oracle AUC uses the simulator's exact probabilities: no model can beat it on this noisy hold-out set.")
    a, b, c = st.columns(3)
    palette = colors()
    with a, st.container(border=True):
        section_title("ROC curve", "Hold-out set")
        figure = go.Figure([
            go.Scatter(x=meta["roc_curve"]["fpr"], y=meta["roc_curve"]["tpr"], mode="lines", name=f"AUC {m['roc_auc']:.3f}",
                       line=dict(color=palette[0], width=2), fill="tozeroy", fillcolor="rgba(106,76,226,0.10)"),
            go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance", line=dict(color="gray", width=1, dash="dot")),
        ])
        figure.update_layout(xaxis_title="False positive rate", yaxis_title="True positive rate", legend=dict(x=0.45, y=0.08))
        chart(figure, 320, key="roc")
    with b, st.container(border=True):
        section_title("Model comparison", "5-fold CV ROC-AUC (± 1 sd)")
        comp = pd.DataFrame(meta["model_comparison"])
        figure = px.bar(comp, x="model", y="cv_auc_mean", error_y="cv_auc_std",
                        text=comp["cv_auc_mean"].map(lambda v: f"{v:.3f}"), color_discrete_sequence=palette[2:3])
        figure.update_traces(marker_cornerradius=4, textposition="inside")
        figure.update_layout(xaxis_title=None, yaxis=dict(range=[0.5, 1], title="ROC-AUC"))
        chart(figure, 320, key="cv")
    with c, st.container(border=True):
        section_title("Confusion matrix", "Threshold 0.5")
        cm = m["confusion_matrix"]
        figure = px.imshow(cm, text_auto=True, x=["Pred. low", "Pred. high"], y=["Actual low", "Actual high"],
                           color_continuous_scale=SEQUENTIAL[theme()])
        figure.update_layout(coloraxis_showscale=False)
        chart(figure, 320, key="cm")
    with st.container(border=True):
        section_title("What drives conversion?", "Permutation importance: drop in hold-out AUC when a feature is shuffled")
        imp = pd.DataFrame(meta["feature_importance"]).head(10).sort_values("importance")
        figure = px.bar(imp, x="importance", y="feature", orientation="h", error_x="std",
                        color_discrete_sequence=palette[:1])
        figure.update_traces(marker_cornerradius=4)
        figure.update_layout(xaxis_title="Δ ROC-AUC", yaxis_title=None)
        chart(figure, 360, key="imp")


def _score_tab(users: list[dict]) -> None:
    bundle = _bundle()
    if not bundle:
        empty_state("Train the model first", "Scoring needs a trained conversion model (see the previous tab).", "brain")
        return
    notice(f"Predictions from the trained {bundle['metadata']['selected_model']} model.", "ml")
    scores = predict_conversion(bundle, users)
    frame = pd.DataFrame([{"name": u.get("name"), "segment": u.get("customer_segment"), "occupation": u.get("occupation"),
                           "high_propensity_probability": p} for u, p in zip(users, scores)])
    left, right = st.columns([1.2, 1])
    with left, st.container(border=True):
        section_title("Predicted propensity across the workspace")
        figure = px.histogram(frame, x="high_propensity_probability", nbins=20, color_discrete_sequence=colors()[:1])
        figure.update_traces(marker_line_width=2, marker_line_color="rgba(0,0,0,0)")
        figure.update_layout(xaxis=dict(range=[0, 1], title="Predicted probability of high propensity"), yaxis_title="Users")
        chart(figure, 300, key="score_hist")
    with right, st.container(border=True):
        section_title("By segment", "Mean predicted probability")
        seg = frame.groupby("segment", as_index=False)["high_propensity_probability"].mean().sort_values("high_propensity_probability")
        figure = px.bar(seg, x="high_propensity_probability", y="segment", orientation="h",
                        text=seg["high_propensity_probability"].map(lambda v: f"{v:.0%}"), color_discrete_sequence=colors()[1:2])
        figure.update_traces(marker_cornerradius=4, textposition="outside", cliponaxis=False)
        figure.update_layout(xaxis=dict(range=[0, 1], tickformat=".0%", title=None), yaxis_title=None)
        chart(figure, 300, key="score_seg")
    st.dataframe(frame.sort_values("high_propensity_probability", ascending=False), width="stretch", hide_index=True)

    st.divider()
    section_title("What-if predictor", "Describe a hypothetical customer; the pipeline builds their profile and the model scores it")
    with st.form("whatif_form"):
        a, b, c = st.columns(3)
        age = a.slider("Age", 18, 75, 30)
        occupation = a.selectbox("Occupation", OCCUPATIONS)
        income = b.selectbox("Income range", INCOME_RANGES, index=2)
        education = b.selectbox("Education", EDUCATION_LEVELS, index=1)
        interests = c.multiselect("Interests", INTERESTS, default=["Technology", "Shopping"])
        shopping = c.selectbox("Shopping preference", SHOPPING_PREFERENCES)
        submitted = st.form_submit_button("Predict", type="primary")
    if submitted:
        try:
            persona = create_custom_persona("What-if customer", age, occupation, education, LOCATIONS[0], income,
                                            interests or ["Technology"], shopping)
            enrich_persona(persona, seed=1)
            probability = predict_conversion(bundle, [persona])[0]
        except ValueError as error:
            st.error(str(error))
        else:
            gauge = go.Figure(go.Indicator(
                mode="gauge+number", value=probability * 100, number={"suffix": "%"},
                gauge={"axis": {"range": [0, 100]}, "bar": {"color": colors()[0]},
                       "threshold": {"line": {"color": colors()[1], "width": 3}, "value": 50}},
                title={"text": "Probability of high conversion propensity"}))
            left, right = st.columns([1, 1.2])
            with left:
                chart(gauge, 260, key="gauge")
            with right:
                psych = persona["psychology"]
                st.markdown(f"**Derived profile:** {persona['behavior']} · motivation *{psych['purchase_motivation']}*")
                st.dataframe(pd.DataFrame([psych["trait_scores"]]).T.rename(columns={0: "score"}), width="stretch")


def render(users: list[dict]) -> None:
    page_header(
        "ML Studio",
        "Real machine learning, trained and evaluated in scikit-learn: unsupervised customer segmentation "
        "and a supervised conversion-propensity model with hold-out metrics and explainability.",
        eyebrow="Intelligence", badges=("ml",),
    )
    seg_tab, model_tab, score_tab = st.tabs(["Segmentation (KMeans)", "Conversion model", "Scoring & what-if"])
    with seg_tab:
        _segmentation_tab(users)
    with model_tab:
        _model_tab()
    with score_tab:
        if users:
            _score_tab(users)
        else:
            empty_state("No users", "Generate synthetic users to score them.", "users")
