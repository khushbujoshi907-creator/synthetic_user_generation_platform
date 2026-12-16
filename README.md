# Synthetic User Research Platform

An AI-assisted product-research workbench. It generates synthetic users with psychological profiles, interviews them, runs experiments on them (A/B concept tests, pricing studies, journey funnels, multi-agent focus groups), trains machine-learning models on the results, and turns everything into prioritised insights and a PDF report.

Every number in the app comes from a computation that runs on your workspace. Nothing is hard-coded for demos. Each result is labelled with how it was produced:

| Badge | Meaning |
|---|---|
| **Rule-based simulation** | Deterministic, transparent rules over persona attributes (persona, behaviour, psychometrics, interviews, journeys, focus groups). These are hypotheses, not observations. |
| **Trained ML model** | scikit-learn models fitted to data and evaluated on held-out data. They learn the simulator, not real customers. |
| **Claude LLM** | Text written by Claude when credentials are available, always with a rule-based fallback. |
| **Statistical analysis** | Standard procedures (paired t-test, Cohen's d, Van Westendorp) applied to simulated responses. |
| **Workspace data** | Aggregates of what is stored in the local database. |

---

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run main.py
```

Open the URL Streamlit prints, then press **Generate starter cohort** on the dashboard. That creates 24 users through the full pipeline, and every page then has data to work with.

**Command line (no UI):**

```bash
python main.py --count 3 --seed 5                  # readable text
python main.py --count 3 --seed 5 --format json    # JSON
python main.py --question "Would you pay for faster delivery?"
```

**Theme:** use the ⋮ menu (top right), then Settings, then Light / Dark / System. Both themes are designed and checked separately.

### Optional: Claude responses

Interviews, the live chat and the focus-group synthesizer narrative can use Claude (`claude-opus-5-5`) through the official Anthropic SDK. To enable them, give the app credentials before starting it:

```bash
ant auth login   # or set ANTHROPIC_API_KEY
```

Without credentials, or if a call fails, the app keeps working. Each answer falls back to the rule-based engine and is labelled with its source. A circuit breaker pauses Claude calls after an error, and **Settings** shows the status and the last error.

| Environment variable | Default | Purpose |
|---|---|---|
| `SYNTH_LLM_MODE` | `auto` | `off` never calls Claude |
| `SYNTH_LLM_MODEL` | `claude-opus-5-5` | Model id |
| `SYNTH_DB_PATH` | `database/synthetic_users.db` | SQLite file (the tests use temporary ones) |

---

## Pages

| Section | Page | What it does |
|---|---|---|
| Workspace | **Dashboard** | KPIs, audience growth, feature ratings, segment mix, recent users, top insights, activity log |
| | **Synthetic Users** | Generate cohorts (size, segment, occupation, age range, seed); search, edit and delete users |
| | **Persona Studio** / **Persona Directory** | Original persona builder and directory (Module 1) |
| Understand | **Behaviour Analysis** | Shopping behaviour distributions (Module 2) |
| | **Psychological Profiling** | Big Five radar against the cohort average, consumer traits, trait correlations, attribute explorer |
| | **AI Interviews** | Batch interviews and live chat; sentiment, pain points and TF-IDF themes |
| | **User Memory** | Per-user conversation memory, topic mix, sentiment trend; answers recall earlier ones |
| Experiment | **Product Testing** | Feature evaluation, including custom features (Module 6) |
| | **Research Lab** | A/B concept test with a paired t-test, effect size and 95% CI; Van Westendorp pricing study |
| | **Journey Simulation** | Monte-Carlo purchase funnel, what-if scenario comparison, single-journey trace |
| | **Multi-Agent Lab** | Focus group with opinion dynamics and moderator, analyst and synthesizer roles; role pipeline (Module 8) |
| Intelligence | **ML Studio** | KMeans segmentation; conversion-propensity model with model selection, hold-out metrics and permutation importance; scoring and what-if |
| | **Insights & Actions** | Rule-mined findings with recommendations and priority; executive summary |
| | **Research Analytics** | Cross-cutting charts over the workspace |
| Deliver | **Reports** | CSV/JSON export and a PDF report including insights, funnel, A/B, pricing, focus-group and ML sections |
| | **Settings** | AI provider status, data export, workspace reset, provenance legend |

---

## Architecture

```
main.py                    CLI entry point; also launches the Streamlit app
frontend/                  Streamlit UI (one file per page)
  app.py                   st.navigation with 5 sections, 17 pages, sidebar status
  state.py                 session state <-> SQLite repository
  components.py            design-system widgets, chart styling, provenance badges
  styles.py                light/dark design tokens -> CSS
.streamlit/config.toml     light and dark themes
modules/
  module1-8.py             original pipeline: persona, behaviour, memory DB,
                           psychology, interview, feature test, journey, agents
  pipeline.py              enrich_persona / generate_cohort (seeded, 1-1000 users)
  psychometrics.py         Big Five + consumer traits conditioned on the persona
  storage.py               WorkspaceRepository: users, artifacts, activity (SQLite)
  interview_service.py     Claude-or-rules interviews with memory recall
  llm.py                   Anthropic SDK wrapper: fallbacks, refusal handling, breaker
  text_analytics.py        lexicon sentiment with negation, TF-IDF themes, pain points
  journey_engine.py        logit step model, Monte-Carlo funnel, scenario comparison
  research_lab.py          A/B concept test, Van Westendorp pricing
  focus_group.py           weighted DeGroot opinion dynamics between agents
  ml_models.py             segmentation + conversion model (scikit-learn)
  insights.py              insight mining over all stored results
tests/                     unittest/pytest suites
```

Data lives in one SQLite file. It has `users`, `artifacts` (interviews, journeys, experiments, model runs and so on, stored as JSON) and `activities`, plus Module 3's `user_memories` table. Generation is reproducible: the same seed always produces the same cohort.

### How the main engines work

- **Psychometrics.** Big Five scores start from persona-conditioned priors (occupation, age, interests) plus seeded noise. Consumer traits such as risk taking, price sensitivity, trust and impulse buying are then derived from the Big Five and income.
- **Journey simulation.** Each step's continuation probability is `sigmoid(base + trait and scenario effects)`. Thousands of sessions per scenario estimate the funnel. The what-if comparison reuses the same random numbers for both scenarios, so the difference reflects the scenario alone.
- **Focus group.** Each agent's initial stance comes from concept fit with its traits. Stances then move each round toward the others', weighted by agreeableness (how persuadable an agent is) and extraversion (how influential it is). The output reports adoption intent, consensus, polarisation and key influencers.
- **Conversion model.**
  - **Data:** a fresh population of 800 personas. Each is labelled by its observed conversion over 30 simulated sessions, split at the median.
  - **Model selection:** logistic regression, random forest and gradient boosting are compared by 5-fold cross-validated ROC-AUC on 600 training rows. The model is then evaluated on 200 hold-out rows.
  - **Reference instance** (seed 7, measured):

    | Metric | Value |
    |---|---|
    | Selected model | random forest |
    | Hold-out ROC-AUC | 0.778 |
    | Oracle AUC (true simulator probabilities) | 0.806 |
    | Accuracy | 71.5% (majority-class baseline: 58.5%) |
    | F1 | 0.67 |

  The gap to the oracle shows how much signal the noisy labels leave to learn.
- **Segmentation.** KMeans runs on 13 standardised features. k is chosen by silhouette score, and segments are named from their strongest z-scores and shown on a PCA map.

---

## Tests

```bash
python -m pytest -q
# or, without pytest:
python -m unittest discover -s tests -p "test_*.py"
```

40 tests cover:
- the original modules and the regression fixes
- psychometrics, storage, the funnel (including step order) and scenario effects
- statistics, text analytics and insights
- interview memory recall
- the Claude fallbacks: refusal, connection error, missing credentials, off mode
- both ML models

The tests use temporary databases and never touch `database/`.

## Fixes to the original code

- Module 1's diversity check crashed with a `TypeError` on enriched personas. It now compares only the identity fields.
- Module 5's topic detection matched substrings ("price" inside "priceless"). It now matches whole words, and confidence is deterministic with a documented basis.
- Module 4 returned unseeded random traits. It now produces a reproducible, persona-conditioned profile and keeps the original keys.
- Module 6 accepted any value for the feature and mixed level formats. It now validates input and normalises levels; pytest also no longer collects `test_features` as a test.
- Module 3's database path can be overridden (`SYNTH_DB_PATH`) for isolated testing.

## Limitations

Synthetic users are simulations. Use them to generate hypotheses, find obvious friction early and rehearse research designs, then validate with real users before making decisions. The ML models learn the simulator, so their accuracy says nothing about real customers.
