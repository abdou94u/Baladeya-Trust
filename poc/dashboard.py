"""Dashboard PoC : python -m streamlit run dashboard.py

Lit directement la base SQLite du PoC (aucun serveur Django requis).
"""
import hashlib
import json
import math
import os
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


def _resolve_db() -> Path:
    """Trouve la base du PoC (variable POC_DB, dossier du script, puis dossier courant)."""
    env = os.environ.get("POC_DB")
    if env:
        return Path(env)
    for folder in (Path(__file__).resolve().parent, Path.cwd()):
        path = folder / "db.sqlite3"
        if path.exists():
            return path
    return Path(__file__).resolve().parent / "db.sqlite3"


DB = _resolve_db()
ENVELOPE_RATIO = 0.15
COST_CAP_RATIO = 0.50

st.set_page_config(page_title="Baladiya-Trust — PoC", page_icon="🏛️", layout="wide")


def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    with sqlite3.connect(DB) as con:
        return pd.read_sql_query(sql, con, params=params)


@st.cache_data(ttl=3)
def load_all():
    municipalities = query("SELECT * FROM core_municipality")
    projects = query(
        """SELECT p.*, m.code AS muni_code, m.name AS muni_name, m.governorate, m.lat, m.lon,
                  m.annual_budget_tnd
           FROM core_project p JOIN core_municipality m ON m.id = p.municipality_id"""
    )
    contributions = query(
        """SELECT c.project_id, COUNT(*) AS voters, SUM(c.amount_tnd) AS contributed
           FROM core_contribution c GROUP BY c.project_id"""
    )
    readings = query(
        "SELECT project_id, timestamp, value FROM core_reading WHERE metric_type='PROGRESS'"
    )
    anomalies = query(
        """SELECT a.*, p.code AS project_code FROM core_anomaly a
           JOIN core_project p ON p.id = a.project_id ORDER BY a.detected_at DESC"""
    )
    runs = query("SELECT * FROM core_agentrun ORDER BY created_at DESC LIMIT 20")
    ledger = query('SELECT * FROM core_ledgerentry ORDER BY "index"')
    return municipalities, projects, contributions, readings, anomalies, runs, ledger


def qf_matching(amounts, envelope):
    millimes = [int(round(float(a) * 1000)) for a in amounts if float(a) > 0]
    if not millimes:
        return 0.0
    root_sum = sum(math.isqrt(m) for m in millimes)
    raw = root_sum * root_sum - sum(millimes)
    return round(min(raw, int(round(envelope * 1000))) / 1000, 3)


def verify_chain(ledger: pd.DataFrame) -> dict:
    prev = "0" * 64
    for _, row in ledger.sort_values("index").iterrows():
        body = json.dumps(json.loads(row["payload"]), sort_keys=True, default=str)
        expected = hashlib.sha256((prev + body).encode()).hexdigest()
        if row["prev_hash"] != prev or row["commitment"] != expected:
            return {"valid": False, "broken_at": int(row["index"])}
        prev = row["commitment"]
    return {"valid": True, "entries": len(ledger)}


if not DB.exists():
    st.error("Base absente. Lancez d'abord : `python manage.py migrate` puis `python manage.py seed_demo --reset`")
    st.stop()

municipalities, projects, contributions, readings, anomalies, runs, ledger = load_all()

projects = projects.merge(contributions, left_on="id", right_on="project_id", how="left")
projects["voters"] = projects["voters"].fillna(0).astype(int)
projects["contributed"] = projects["contributed"].fillna(0.0)
projects["envelope"] = (
    projects["annual_budget_tnd"] * ENVELOPE_RATIO
).combine(projects["estimated_cost_tnd"] * COST_CAP_RATIO, min)

# matching par projet (recalcul local, même formule que le backend)
matching = {}
for _, row in projects.iterrows():
    amounts = query(
        "SELECT amount_tnd FROM core_contribution WHERE project_id = ?", (int(row["id"]),)
    )["amount_tnd"].tolist()
    matching[int(row["id"])] = qf_matching(amounts, float(row["envelope"]))
projects["matching"] = projects["id"].map(matching)

st.title("🏛️ Baladiya-Trust — Proof of Concept")
st.caption("Budget participatif · financement quadratique · agent LangGraph · registre inviolable")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Municipalités", len(municipalities))
k2.metric("Projets", len(projects))
k3.metric("Votes", int(projects["voters"].sum()))
k4.metric("Anomalies", len(anomalies))
k5.metric("Entrées registre", len(ledger))

tabs = st.tabs(["🗺️ Carte", "📈 Avancement", "💰 Financement", "🚨 Anomalies", "🤖 Agent", "🔗 Registre"])

# ------------------------------------------------------------------ carte
with tabs[0]:
    agg = (
        projects.groupby(["muni_code", "muni_name", "governorate", "lat", "lon"])
        .agg(projets=("id", "count"), votes=("voters", "sum"), budget=("annual_budget_tnd", "first"))
        .reset_index()
    )
    anomalies_by_muni = anomalies.merge(
        projects[["id", "muni_code"]].rename(columns={"id": "pid"}),
        left_on="project_id", right_on="pid", how="left"
    ).groupby("muni_code").size()
    agg["anomalies"] = agg["muni_code"].map(anomalies_by_muni).fillna(0).astype(int)

    fig = go.Figure(
        go.Scattergeo(
            lat=agg["lat"],
            lon=agg["lon"],
            text=agg["muni_name"] + "<br>Projets : " + agg["projets"].astype(str)
            + "<br>Anomalies : " + agg["anomalies"].astype(str),
            marker=dict(
                size=agg["projets"] * 12 + 20,
                color=agg["anomalies"],
                colorscale="OrRd",
                line=dict(width=1, color="white"),
                showscale=True,
                colorbar=dict(title="Anomalies"),
            ),
        )
    )
    fig.update_geos(scope="africa", center=dict(lat=34.5, lon=9.5), projection_scale=9,
                    showcountries=True, countrycolor="#cccccc")
    fig.update_layout(height=430, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(agg[["muni_name", "projets", "votes", "anomalies"]], use_container_width=True)

# -------------------------------------------------------------- avancement
with tabs[1]:
    muni = st.selectbox("Municipalité", sorted(projects["muni_code"].unique()), key="muni_progress")
    subset = projects[projects["muni_code"] == muni]
    project_code = st.selectbox("Projet", sorted(subset["code"]), key="project_progress")
    pid = int(subset[subset["code"] == project_code]["id"].iloc[0])

    series = readings[readings["project_id"] == pid].copy()
    series["timestamp"] = pd.to_datetime(series["timestamp"], utc=True)
    series = series.sort_values("timestamp")
    disbursed = float(subset[subset["code"] == project_code]["disbursed_pct"].iloc[0])

    fig = go.Figure()
    fig.add_scatter(x=series["timestamp"], y=series["value"], mode="lines+markers", name="Avancement (%)")
    fig.add_hline(y=disbursed, line_dash="dash", line_color="orange", annotation_text=f"Décaissé {disbursed:.0f}%")
    fig.add_hline(y=disbursed - 20, line_dash="dot", line_color="red", annotation_text="Seuil -20%")
    fig.update_layout(height=420, yaxis_title="%", xaxis_title=None,
                      margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig, use_container_width=True)

# -------------------------------------------------------------- financement
with tabs[2]:
    st.subheader("Financement quadratique : beaucoup de petits votes > un gros vote")

    demo = projects[projects["code"].str.startswith("DEMO-")]
    if not demo.empty:
        st.markdown("**Scénarios de démonstration**")
        st.dataframe(
            demo[["code", "title_fr", "voters", "contributed", "matching", "envelope", "status"]],
            use_container_width=True,
        )

    top = projects.sort_values("matching", ascending=False).head(12)
    fig = go.Figure()
    fig.add_bar(x=top["code"], y=top["contributed"], name="Contributions (TND)")
    fig.add_bar(x=top["code"], y=top["matching"], name="Matching QF (TND)")
    fig.update_layout(barmode="group", height=420, yaxis_title="TND",
                      margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        projects[["code", "muni_code", "voters", "contributed", "matching", "envelope", "status"]]
        .sort_values("matching", ascending=False),
        use_container_width=True,
    )

# ---------------------------------------------------------------- anomalies
with tabs[3]:
    if anomalies.empty:
        st.info("Aucune anomalie. Lancez : `python manage.py simulate --project PROP-1002 --progress 6 --disbursed 30`")
    else:
        st.dataframe(
            anomalies[
                [
                    "project_code",
                    "severity",
                    "anomaly_type",
                    "lag_pct",
                    "score",
                    "model_score",
                    "method",
                    "detected_at",
                ]
            ],
            use_container_width=True,
        )
        crit = anomalies[anomalies["severity"] == "CRITICAL"]
        st.error(f"{len(crit)} projet(s) bloqué(s) : retard > 20 % du décaissement.")

# -------------------------------------------------------------------- agent
with tabs[4]:
    if runs.empty:
        st.info("Aucune exécution. Lancez : `python manage.py shell` ou POST /api/agent/run/")
    else:
        labels = runs.apply(lambda r: f"{r['thread_id']} — {r['project_code']} — {r['created_at']}", axis=1)
        choice = st.selectbox("Exécution", labels.tolist())
        run = runs.iloc[labels.tolist().index(choice)]
        st.write(f"**Recommandation :** {run['recommendation']}")
        st.write(f"**Confiance :** {run['confidence']}")
        steps = json.loads(run["steps"]) if isinstance(run["steps"], str) else run["steps"]
        for i, step in enumerate(steps, 1):
            with st.expander(f"{i}. {step.get('node')}", expanded=True):
                st.json({k: v for k, v in step.items() if k != "node"})

# ------------------------------------------------------------------ registre
with tabs[5]:
    if ledger.empty:
        st.info("Registre vide. Lancez l'agent sur un projet sain pour ancrer une tranche.")
    else:
        st.dataframe(ledger[["index", "tx_hash", "commitment", "created_at"]], use_container_width=True)
        verdict = verify_chain(ledger)
        if verdict["valid"]:
            st.success(f"Chaîne valide : {verdict['entries']} entrée(s) vérifiée(s).")
        else:
            st.error(f"Chaîne cassée à l'entrée {verdict['broken_at']}.")
        with st.expander("Détail d'une entrée"):
            idx = st.selectbox("Index", ledger["index"].tolist())
            row = ledger[ledger["index"] == idx].iloc[0]
            st.json(json.loads(row["payload"]) if isinstance(row["payload"], str) else row["payload"])
