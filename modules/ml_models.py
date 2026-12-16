"""Trained machine-learning models (scikit-learn).

Unlike the rule-based simulation modules, everything here is *learned from
data* and evaluated on held-out data:

1. ``segment_users``: unsupervised KMeans segmentation of workspace users
   on standardised psychographic and demographic features. ``k`` is chosen
   by silhouette score; clusters get descriptive names from their most
   distinctive features; PCA provides a 2-D projection for plotting.

2. ``train_conversion_model``: supervised conversion-propensity model.
   Training data is a fresh synthetic population whose 0/1 conversion labels
   come from one stochastic journey session each (``journey_engine``).
   Logistic regression, random forest and gradient boosting are compared with
   5-fold cross-validated ROC-AUC; the best is refit and evaluated on a
   stratified 25% hold-out set. Because the simulator's exact conversion
   probability is known, the report also includes the *oracle* AUC (the
   best achievable on that noisy hold-out), so model quality can be judged
   honestly.

Important: the conversion model learns the behaviour of the simulator, not
of real customers. It is a surrogate model for fast what-if scoring.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from modules.module3 import DB_DIR
from modules.psychometrics import BIG_FIVE, CONSUMER_TRAITS, income_index

MODEL_DIR = DB_DIR / "models"
CONVERSION_MODEL_PATH = MODEL_DIR / "conversion_model.joblib"

_EDUCATION_ORDER = {"high school": 0.0, "diploma": 0.33, "graduate": 0.66, "postgraduate": 1.0}

SEGMENTATION_FEATURES = ["age", "income", *BIG_FIVE, *CONSUMER_TRAITS]
NUMERIC_FEATURES = ["age", "income", "education", "interest_count", *BIG_FIVE, *CONSUMER_TRAITS]
CATEGORICAL_FEATURES = ["occupation", "shopping_preference"]

FEATURE_LABELS = {
    "age": "Age",
    "income": "Income level",
    "education": "Education level",
    "interest_count": "Number of interests",
    "openness": "Openness",
    "conscientiousness": "Conscientiousness",
    "extraversion": "Extraversion",
    "agreeableness": "Agreeableness",
    "neuroticism": "Neuroticism",
    "risk_taking": "Risk taking",
    "price_sensitivity": "Price sensitivity",
    "brand_loyalty": "Brand loyalty",
    "technology_adoption": "Technology adoption",
    "trust_level": "Trust level",
    "impulse_buying": "Impulse buying",
    "occupation": "Occupation",
    "shopping_preference": "Shopping preference",
}

_ARCHETYPE_WORDS = {
    "technology_adoption": ("Tech-forward", "Tech-cautious"),
    "price_sensitivity": ("Price-driven", "Price-relaxed"),
    "brand_loyalty": ("Brand-loyal", "Brand-switching"),
    "trust_level": ("Trusting", "Sceptical"),
    "impulse_buying": ("Impulsive", "Deliberate"),
    "risk_taking": ("Adventurous", "Risk-averse"),
    "openness": ("Curious", "Traditional"),
    "conscientiousness": ("Methodical", "Spontaneous"),
    "extraversion": ("Social", "Reserved"),
    "agreeableness": ("Cooperative", "Independent"),
    "neuroticism": ("Anxious", "Calm"),
    "income": ("Affluent", "Budget-limited"),
    "age": ("Mature", "Young"),
}


def feature_frame(users: list[dict[str, Any]]) -> pd.DataFrame:
    """Flatten enriched users into a model-ready DataFrame."""
    rows = []
    for user in users:
        psychology = user.get("psychology") or {}
        big_five = psychology.get("big_five") or {}
        traits = psychology.get("trait_scores") or {}
        age = user.get("age")
        row = {
            "user_id": user.get("user_id"),
            "age": float(age) if isinstance(age, (int, float)) and not isinstance(age, bool) else 35.0,
            "income": income_index(user.get("income_range")),
            "education": _EDUCATION_ORDER.get(str(user.get("education", "")).casefold(), 0.5),
            "interest_count": float(len(user.get("interests") or [])),
            "occupation": str(user.get("occupation") or "other"),
            "shopping_preference": str(user.get("shopping_preference") or "Both"),
        }
        for trait in BIG_FIVE:
            row[trait] = float(big_five.get(trait, 0.5))
        for trait in CONSUMER_TRAITS:
            row[trait] = float(traits.get(trait, 0.5))
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Unsupervised segmentation
# --------------------------------------------------------------------------
def _archetype_name(z_scores: pd.Series) -> str:
    ranked = z_scores.reindex(list(_ARCHETYPE_WORDS)).dropna()
    ranked = ranked.reindex(ranked.abs().sort_values(ascending=False).index)
    words = []
    for feature, value in ranked.items():
        if abs(value) < 0.25 or len(words) == 2:
            break
        words.append(_ARCHETYPE_WORDS[feature][0 if value > 0 else 1])
    return " · ".join(words) if words else "Mainstream"


def segment_users(users: list[dict[str, Any]], k: int | None = None, seed: int = 42) -> dict[str, Any]:
    """KMeans segmentation with silhouette-based model selection."""
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA
    from sklearn.metrics import silhouette_score
    from sklearn.preprocessing import StandardScaler

    if len(users) < 6:
        raise ValueError("At least 6 synthetic users are needed for ML segmentation.")
    frame = feature_frame(users)
    data = frame[SEGMENTATION_FEATURES].astype(float)
    scaled = StandardScaler().fit_transform(data)

    max_k = min(7, len(users) - 1)
    candidates = [k] if k else list(range(2, max_k + 1))
    if k is not None and not 2 <= k <= max_k:
        raise ValueError(f"Number of segments must be between 2 and {max_k}.")
    scores: dict[int, float] = {}
    models = {}
    for candidate in candidates:
        model = KMeans(n_clusters=candidate, n_init=10, random_state=seed)
        labels = model.fit_predict(scaled)
        if len(set(labels)) < 2:
            continue
        scores[candidate] = float(silhouette_score(scaled, labels))
        models[candidate] = (model, labels)
    if not scores:
        raise ValueError("Segmentation failed: the users are too similar to separate.")
    best_k = max(scores, key=scores.get)
    model, labels = models[best_k]

    projection = PCA(n_components=2, random_state=seed).fit(scaled)
    coords = projection.transform(scaled)

    overall_mean = data.mean()
    overall_std = data.std(ddof=0).replace(0, 1)
    profiles = []
    names: dict[int, str] = {}
    used_names: set[str] = set()
    for cluster in range(best_k):
        members = data[labels == cluster]
        z_scores = (members.mean() - overall_mean) / overall_std
        name = _archetype_name(z_scores)
        if name in used_names:
            name = f"{name} ({cluster + 1})"
        used_names.add(name)
        names[cluster] = name
        top = z_scores.reindex(z_scores.abs().sort_values(ascending=False).index)[:4]
        profiles.append({
            "cluster": cluster,
            "name": name,
            "size": int(len(members)),
            "share": round(len(members) / len(data), 3),
            "means": {feature: round(float(value), 3) for feature, value in members.mean().items()},
            "distinctive_features": [
                {"feature": FEATURE_LABELS[feature], "z_score": round(float(value), 2)}
                for feature, value in top.items()
            ],
        })

    assignments = [
        {
            "user_id": frame.loc[index, "user_id"],
            "cluster": int(labels[index]),
            "segment_name": names[int(labels[index])],
            "pc1": round(float(coords[index, 0]), 4),
            "pc2": round(float(coords[index, 1]), 4),
        }
        for index in range(len(frame))
    ]
    return {
        "model": "KMeans (k-means++, n_init=10) on standardised features",
        "k": best_k,
        "silhouette": round(scores[best_k], 4),
        "silhouette_by_k": {str(key): round(value, 4) for key, value in scores.items()},
        "explained_variance": [round(float(v), 4) for v in projection.explained_variance_ratio_],
        "features": [FEATURE_LABELS[name] for name in SEGMENTATION_FEATURES],
        "profiles": profiles,
        "assignments": assignments,
        "n_users": len(users),
    }


# --------------------------------------------------------------------------
# Supervised conversion-propensity model
# --------------------------------------------------------------------------
def _preprocessor():
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    return ColumnTransformer([
        ("numeric", StandardScaler(), NUMERIC_FEATURES),
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
    ])


def _candidate_models(seed: int) -> dict[str, Any]:
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    return {
        "Logistic regression": LogisticRegression(max_iter=2000),
        "Random forest": RandomForestClassifier(
            n_estimators=150, max_depth=6, min_samples_leaf=5, random_state=seed
        ),
        "Gradient boosting": GradientBoostingClassifier(
            n_estimators=150, max_depth=2, learning_rate=0.05, random_state=seed
        ),
    }


SESSIONS_PER_PERSONA = 30


def build_training_set(size: int = 800, seed: int = 7, scenario=None) -> tuple[list[dict], np.ndarray, np.ndarray, float]:
    """Fresh synthetic population labelled from simulated behaviour.

    Each persona is observed for ``SESSIONS_PER_PERSONA`` stochastic journey
    sessions. The label is 1 ("high-propensity customer") when the observed
    conversion rate is above the population median. That mirrors how
    propensity labels are built from purchase frequency in real CRM data.
    Returns (population, labels, oracle_probability, threshold).
    """
    import random

    from modules.journey_engine import Scenario, conversion_probability, simulate_session
    from modules.pipeline import generate_cohort

    if not 200 <= int(size) <= 5000:
        raise ValueError("Training size must be between 200 and 5000 personas.")
    scenario = scenario or Scenario()
    population = generate_cohort(int(size), age_range=(18, 70), seed=seed)
    rng = random.Random(seed + 1)
    observed = np.array([
        sum(simulate_session(user, scenario, rng)["converted"] for _ in range(SESSIONS_PER_PERSONA))
        / SESSIONS_PER_PERSONA
        for user in population
    ])
    threshold = float(np.median(observed))
    labels = (observed > threshold).astype(int)
    oracle = np.array([conversion_probability(user, scenario) for user in population])
    return population, labels, oracle, threshold


def train_conversion_model(size: int = 800, seed: int = 7, scenario=None, save: bool = True) -> dict[str, Any]:
    """Train, select and evaluate the conversion-propensity model."""
    from sklearn.inspection import permutation_importance
    from sklearn.metrics import (
        accuracy_score, brier_score_loss, confusion_matrix, f1_score, precision_score,
        recall_score, roc_auc_score, roc_curve,
    )
    from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
    from sklearn.pipeline import Pipeline

    population, labels, oracle, threshold = build_training_set(size, seed, scenario)
    if labels.min() == labels.max():
        raise ValueError("The simulated outcomes contain a single class; adjust the scenario.")
    features = feature_frame(population)[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    x_train, x_test, y_train, y_test, _, oracle_test = train_test_split(
        features, labels, oracle, test_size=0.25, stratify=labels, random_state=seed
    )

    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    comparison = []
    for name, estimator in _candidate_models(seed).items():
        pipeline = Pipeline([("prep", _preprocessor()), ("model", estimator)])
        cv_scores = cross_val_score(pipeline, x_train, y_train, cv=folds, scoring="roc_auc")
        comparison.append({
            "model": name,
            "cv_auc_mean": round(float(cv_scores.mean()), 4),
            "cv_auc_std": round(float(cv_scores.std()), 4),
        })
    best_name = max(comparison, key=lambda row: row["cv_auc_mean"])["model"]
    best = Pipeline([("prep", _preprocessor()), ("model", _candidate_models(seed)[best_name])])
    best.fit(x_train, y_train)

    probabilities = best.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    fpr, tpr, _ = roc_curve(y_test, probabilities)
    step = max(1, len(fpr) // 60)

    importance = permutation_importance(
        best, x_test, y_test, scoring="roc_auc", n_repeats=8, random_state=seed, n_jobs=1
    )
    importances = sorted(
        (
            {
                "feature": FEATURE_LABELS[column],
                "importance": round(float(mean), 4),
                "std": round(float(std), 4),
            }
            for column, mean, std in zip(features.columns, importance.importances_mean, importance.importances_std)
        ),
        key=lambda row: row["importance"],
        reverse=True,
    )

    majority = max(float(y_test.mean()), 1 - float(y_test.mean()))
    metadata = {
        "model_type": "conversion_propensity",
        "selected_model": best_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_population": int(size),
        "train_rows": int(len(x_train)),
        "test_rows": int(len(x_test)),
        "positive_rate": round(float(labels.mean()), 4),
        "seed": seed,
        "model_comparison": comparison,
        "metrics": {
            "roc_auc": round(float(roc_auc_score(y_test, probabilities)), 4),
            "oracle_auc": round(float(roc_auc_score(y_test, oracle_test)), 4),
            "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
            "baseline_accuracy": round(majority, 4),
            "precision": round(float(precision_score(y_test, predictions, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, predictions, zero_division=0)), 4),
            "f1": round(float(f1_score(y_test, predictions, zero_division=0)), 4),
            "brier": round(float(brier_score_loss(y_test, probabilities)), 4),
            "confusion_matrix": confusion_matrix(y_test, predictions).tolist(),
        },
        "roc_curve": {"fpr": [round(float(v), 4) for v in fpr[::step]] + [1.0],
                      "tpr": [round(float(v), 4) for v in tpr[::step]] + [1.0]},
        "feature_importance": importances,
        "label_threshold": round(threshold, 4),
        "label_source": (
            f"High-propensity = observed conversion rate over {SESSIONS_PER_PERSONA} simulated "
            f"journey sessions above the population median ({threshold:.1%}); baseline scenario"
        ),
        "disclaimer": "Surrogate model of the simulator, not of real customers.",
    }
    bundle = {"pipeline": best, "metadata": metadata}
    if save:
        import joblib

        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, CONVERSION_MODEL_PATH)
    return bundle


def load_conversion_model() -> dict[str, Any] | None:
    if not CONVERSION_MODEL_PATH.exists():
        return None
    try:
        import joblib

        bundle = joblib.load(CONVERSION_MODEL_PATH)
    except Exception:  # noqa: BLE001 - a corrupt/incompatible file means "retrain"
        return None
    return bundle if isinstance(bundle, dict) and "pipeline" in bundle else None


def predict_conversion(bundle: dict[str, Any], users: list[dict[str, Any]]) -> list[float]:
    """Predicted probability that each user is a high-propensity customer."""
    if not users:
        return []
    features = feature_frame(users)[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    return [round(float(value), 4) for value in bundle["pipeline"].predict_proba(features)[:, 1]]
