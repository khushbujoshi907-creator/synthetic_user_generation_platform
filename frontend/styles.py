"""Design-system CSS. Tokens are selected per theme (light / dark).

Streamlit renders native widgets from ``.streamlit/config.toml``; this CSS
styles the custom HTML components (hero, KPI cards, insight cards, badges)
and polishes layout. ``get_css`` is called with the active theme type from
``st.context.theme``.
"""

from __future__ import annotations

TOKENS = {
    "light": {
        "bg": "#f6f5fb",
        "surface": "#ffffff",
        "surface-2": "#f4f2fc",
        "border": "#e3e0f0",
        "text": "#1b1830",
        "muted": "#5f5b78",
        "subtle": "#8a86a3",
        "primary": "#6a4ce2",
        "primary-soft": "#efebfd",
        "blue": "#257de0",
        "shadow": "0 1px 2px rgba(27,24,48,.04), 0 6px 20px rgba(27,24,48,.05)",
        "shadow-hover": "0 2px 4px rgba(27,24,48,.05), 0 14px 34px rgba(106,76,226,.12)",
        "hero": "linear-gradient(120deg, rgba(106,76,226,.10) 0%, rgba(37,125,224,.08) 55%, rgba(0,184,148,.05) 100%)",
        "good": "#0a7d1d", "good-soft": "#e6f6e9",
        "warn": "#9a6300", "warn-soft": "#fff4dc",
        "bad": "#c22f30", "bad-soft": "#fdeaea",
        "info": "#1f63b8", "info-soft": "#e7f1fd",
    },
    "dark": {
        "bg": "#0f0e1d",
        "surface": "#15132a",
        "surface-2": "#1c1a33",
        "border": "#2c2950",
        "text": "#ecebf5",
        "muted": "#b0acc9",
        "subtle": "#8581a3",
        "primary": "#9887ef",
        "primary-soft": "#26214a",
        "blue": "#519ced",
        "shadow": "0 1px 2px rgba(0,0,0,.3), 0 8px 24px rgba(0,0,0,.25)",
        "shadow-hover": "0 2px 6px rgba(0,0,0,.35), 0 16px 38px rgba(152,135,239,.18)",
        "hero": "linear-gradient(120deg, rgba(152,135,239,.18) 0%, rgba(51,140,237,.12) 55%, rgba(0,168,136,.08) 100%)",
        "good": "#4fd16a", "good-soft": "#163322",
        "warn": "#f2b84b", "warn-soft": "#3a2c10",
        "bad": "#f07c7d", "bad-soft": "#3d1a20",
        "info": "#7ab4f3", "info-soft": "#152a45",
    },
}

_CSS = """
<style>
:root { %(vars)s }

/* ---------- layout ---------- */
[data-testid="stMain"] .block-container { max-width: 1480px; padding: 1.4rem 2.2rem 3rem; }
[data-testid="stHeader"] { background: transparent; }
h1, h2, h3 { letter-spacing: -0.025em; }
h1 { font-weight: 750 !important; }
h3 { font-size: 1.02rem !important; font-weight: 650 !important; }
[data-testid="stSidebar"] { border-right: 1px solid var(--border); }
[data-testid="stSidebarNav"] a { border-radius: 10px; transition: background .15s ease; }
[data-testid="stSidebarNavSeparator"] { display: none; }

/* ---------- brand ---------- */
.brand { display:flex; align-items:center; gap:11px; padding: .2rem 0 .4rem; }
.brand-mark { width:36px; height:36px; border-radius:11px; flex:0 0 36px;
  background: linear-gradient(135deg, #7c5cff 0%%, #3b82f6 100%%);
  display:flex; align-items:center; justify-content:center; box-shadow: 0 6px 16px rgba(106,76,226,.35); }
.brand-mark svg { width:20px; height:20px; fill:#fff; }
.brand-title { font-weight:750; font-size:14px; line-height:1.2; color:var(--text); letter-spacing:-.02em; }
.brand-sub { font-size:11px; color:var(--subtle); margin-top:2px; }

/* ---------- hero ---------- */
.hero { position:relative; overflow:hidden; border:1px solid var(--border); border-radius:20px;
  padding: 26px 28px 22px; margin: 0 0 22px; background: var(--hero), var(--surface);
  animation: rise .45s ease both; }
.hero::after { content:""; position:absolute; right:-80px; top:-90px; width:260px; height:260px; border-radius:50%%;
  background: radial-gradient(circle, rgba(124,92,255,.22), transparent 65%%); pointer-events:none; }
.hero-eyebrow { display:inline-flex; align-items:center; gap:7px; font-size:11px; font-weight:700;
  text-transform:uppercase; letter-spacing:.09em; color:var(--primary); }
.hero-eyebrow .dot { width:7px; height:7px; border-radius:50%%; background:var(--primary);
  box-shadow:0 0 0 4px var(--primary-soft); animation: pulse 2.4s ease-in-out infinite; }
.hero h1.hero-title { margin:.35rem 0 .25rem; padding:0; font-size: clamp(1.6rem, 2.4vw, 2.15rem); line-height:1.15;
  background: linear-gradient(90deg, var(--text) 0%%, var(--primary) 100%%); -webkit-background-clip:text;
  background-clip:text; color: transparent; }
.hero-desc { color:var(--muted); font-size:14px; max-width: 860px; line-height:1.55; }
.hero-badges { margin-top: 12px; display:flex; gap:6px; flex-wrap:wrap; }

/* ---------- badges ---------- */
.badge { display:inline-flex; align-items:center; gap:5px; padding:3px 9px; border-radius:999px;
  font-size:11px; font-weight:650; border:1px solid transparent; white-space:nowrap; }
.badge svg { width:12px; height:12px; }
.badge-sim { background:var(--info-soft); color:var(--info); }
.badge-ml { background:var(--good-soft); color:var(--good); }
.badge-llm { background:var(--primary-soft); color:var(--primary); }
.badge-stat { background:var(--warn-soft); color:var(--warn); }
.badge-neutral { background:var(--surface-2); color:var(--muted); border-color:var(--border); }

/* ---------- cards ---------- */
.kpi { position:relative; background:var(--surface); border:1px solid var(--border); border-radius:16px;
  padding:16px 17px 14px; box-shadow:var(--shadow); min-height:118px; transition: transform .18s ease, box-shadow .18s ease;
  animation: rise .5s ease both; }
.kpi:hover { transform: translateY(-2px); box-shadow: var(--shadow-hover); }
.kpi-head { display:flex; justify-content:space-between; align-items:center; gap:8px; color:var(--muted);
  font-size:12px; font-weight:600; }
.kpi-icon { width:34px; height:34px; border-radius:10px; display:flex; align-items:center; justify-content:center;
  background: linear-gradient(135deg, rgba(124,92,255,.16), rgba(59,130,246,.14)); color:var(--primary); }
.kpi-icon svg { width:18px; height:18px; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round; }
.kpi-value { font-size:27px; font-weight:780; letter-spacing:-.04em; color:var(--text); margin-top:10px; line-height:1.05;
  font-variant-numeric: tabular-nums; }
.kpi-note { font-size:11.5px; color:var(--subtle); margin-top:6px; line-height:1.35; }

.card { background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:16px 18px;
  box-shadow:var(--shadow); transition: transform .18s ease, box-shadow .18s ease; height:100%%; }
.card:hover { transform: translateY(-2px); box-shadow: var(--shadow-hover); }
.card-title { font-weight:700; color:var(--text); font-size:14px; }
.card-meta { color:var(--muted); font-size:12px; margin:3px 0 10px; }
.avatar { width:40px; height:40px; flex:0 0 40px; border-radius:12px; display:flex; align-items:center; justify-content:center;
  font-weight:750; color:#fff; font-size:15px; background: linear-gradient(135deg,#7c5cff,#3b82f6); }
.row { display:flex; gap:11px; align-items:center; }
.tag { display:inline-block; background:var(--surface-2); color:var(--muted); border:1px solid var(--border);
  border-radius:999px; padding:2px 9px; font-size:11px; font-weight:550; margin:2px 4px 2px 0; }
.kv { display:flex; justify-content:space-between; gap:10px; padding:7px 0; border-top:1px solid var(--border);
  font-size:12px; color:var(--muted); }
.kv strong { color:var(--text); font-weight:650; text-align:right; }
.meter { height:6px; border-radius:6px; background:var(--surface-2); overflow:hidden; margin-top:4px; }
.meter > span { display:block; height:100%%; border-radius:6px; background: linear-gradient(90deg,#7c5cff,#3b82f6); }

/* ---------- insights ---------- */
.insight { display:flex; gap:13px; background:var(--surface); border:1px solid var(--border); border-radius:14px;
  padding:14px 16px; margin-bottom:10px; box-shadow:var(--shadow); animation: rise .45s ease both; }
.insight-icon { width:34px; height:34px; flex:0 0 34px; border-radius:10px; display:flex; align-items:center; justify-content:center; }
.insight-icon svg { width:18px; height:18px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
.insight.opportunity .insight-icon { background:var(--good-soft); color:var(--good); }
.insight.risk .insight-icon { background:var(--bad-soft); color:var(--bad); }
.insight.info .insight-icon { background:var(--info-soft); color:var(--info); }
.insight-title { font-weight:700; color:var(--text); font-size:13.5px; }
.insight-detail { color:var(--muted); font-size:12.5px; margin-top:3px; line-height:1.45; }
.insight-reco { color:var(--text); font-size:12.5px; margin-top:7px; }
.insight-reco b { color:var(--primary); }
.insight-meta { display:flex; gap:6px; margin-top:8px; flex-wrap:wrap; }

/* ---------- lists / activity ---------- */
.list-row { display:flex; align-items:center; gap:10px; padding:9px 0; border-bottom:1px solid var(--border); }
.list-row:last-child { border-bottom:0; }
.list-copy { display:flex; flex-direction:column; min-width:0; flex:1; }
.list-copy strong { color:var(--text); font-size:13px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.list-copy span { color:var(--muted); font-size:11.5px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.list-time { color:var(--subtle); font-size:11px; white-space:nowrap; }
.dot-mark { width:8px; height:8px; flex:0 0 8px; border-radius:50%%; background:var(--primary); box-shadow:0 0 0 4px var(--primary-soft); }

/* ---------- journey / agents ---------- */
.step { background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:12px; text-align:center; min-height:96px; }
.step-n { color:var(--primary); font-size:10.5px; font-weight:750; letter-spacing:.07em; text-transform:uppercase; }
.step-t { color:var(--text); font-size:13px; font-weight:650; margin-top:6px; }
.step-p { color:var(--muted); font-size:11.5px; margin-top:5px; }
.bubble { border:1px solid var(--border); background:var(--surface); border-radius:14px; padding:10px 13px; margin:6px 0; }
.bubble.moderator { background:var(--primary-soft); border-color:transparent; }
.bubble-who { font-size:11.5px; font-weight:700; color:var(--text); display:flex; gap:8px; align-items:center; }
.bubble-text { font-size:13px; color:var(--muted); margin-top:3px; line-height:1.5; }

/* ---------- empty state ---------- */
.empty { text-align:center; border:1.5px dashed var(--border); border-radius:18px; padding:38px 22px; background:var(--surface); }
.empty-icon { width:52px; height:52px; border-radius:16px; margin:0 auto 12px; display:flex; align-items:center; justify-content:center;
  background: linear-gradient(135deg, rgba(124,92,255,.16), rgba(59,130,246,.14)); color:var(--primary); }
.empty-icon svg { width:26px; height:26px; fill:none; stroke:currentColor; stroke-width:1.7; stroke-linecap:round; stroke-linejoin:round; }
.empty strong { color:var(--text); font-size:16px; }
.empty p { color:var(--muted); font-size:13px; margin:6px auto 0; max-width:520px; }

.notice { border:1px solid var(--border); background:var(--surface-2); color:var(--muted); padding:9px 13px;
  border-radius:12px; font-size:12px; margin:0 0 16px; display:flex; gap:8px; align-items:center; }
.small-muted { color:var(--muted); font-size:12px; }

/* ---------- legacy class aliases (older page markup) ---------- */
.profile-card, .agent-card { background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:16px 18px;
  box-shadow:var(--shadow); height:100%%; transition: transform .18s ease, box-shadow .18s ease; }
.profile-card:hover, .agent-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-hover); }
.profile-name { font-weight:700; color:var(--text); font-size:14px; }
.profile-meta { color:var(--muted); font-size:12px; margin:3px 0 10px; }
.status-pill { display:inline-block; padding:3px 9px; border-radius:999px; background:var(--primary-soft); color:var(--primary); font-size:11px; font-weight:650; }
.dashboard-summary-line { display:flex; justify-content:space-between; gap:10px; padding:7px 0; border-top:1px solid var(--border); font-size:12px; color:var(--muted); }
.dashboard-summary-line strong { color:var(--text); }
.insight-box { border-left:3px solid var(--primary); background:var(--primary-soft); padding:12px 14px; border-radius:0 12px 12px 0; color:var(--text); font-size:13px; }

/* ---------- native widget polish ---------- */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius:16px; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  font-weight:650; transition: transform .12s ease, box-shadow .15s ease; }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"] {
  background: linear-gradient(135deg, #7c5cff 0%%, #3b82f6 100%%); border:0; color:#fff;
  box-shadow: 0 6px 16px rgba(106,76,226,.28); }
.stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
  transform: translateY(-1px); box-shadow: 0 10px 22px rgba(106,76,226,.36); color:#fff; }
[data-testid="stMetric"] { background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:12px 15px; box-shadow:var(--shadow); }
[data-testid="stTabs"] [data-baseweb="tab-list"] { gap: 4px; }
[data-testid="stTabs"] button[data-baseweb="tab"] { border-radius:10px 10px 0 0; padding: 6px 12px; }
[data-testid="stExpander"] details { border-radius:14px; }

@keyframes rise { from { opacity:0; transform: translateY(6px); } to { opacity:1; transform:none; } }
@keyframes pulse { 0%%,100%% { box-shadow:0 0 0 4px var(--primary-soft); } 50%% { box-shadow:0 0 0 7px var(--primary-soft); } }
@media (max-width: 900px) {
  [data-testid="stMain"] .block-container { padding: 1rem .9rem 2rem; }
  .hero { padding: 20px 18px; }
  .kpi-value { font-size: 23px; }
}
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
</style>
"""


def get_css(theme: str = "light") -> str:
    tokens = TOKENS.get(theme, TOKENS["light"])
    variables = " ".join(f"--{name}: {value};" for name, value in tokens.items())
    return _CSS % {"vars": variables}


# Backward compatibility: the original module exported APP_CSS.
APP_CSS = get_css("light")
