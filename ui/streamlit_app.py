"""Streamlit dashboard with JWT authentication."""
from __future__ import annotations

import os

import httpx
import pandas as pd
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


def _auth_headers() -> dict[str, str]:
    token = st.session_state.get("token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _handle_unauthorized() -> None:
    st.session_state["token"] = None
    st.session_state["user"] = None
    st.error("Session expirée. Veuillez vous reconnecter.")
    st.stop()


def api_get(path: str):
    response = httpx.get(
        f"{API_BASE_URL}{path}", headers=_auth_headers(), timeout=5.0
    )
    if response.status_code == 401:
        _handle_unauthorized()
    response.raise_for_status()
    return response.json()


def api_patch(path: str, payload: dict):
    response = httpx.patch(
        f"{API_BASE_URL}{path}",
        json=payload,
        headers=_auth_headers(),
        timeout=5.0,
    )
    if response.status_code == 401:
        _handle_unauthorized()
    response.raise_for_status()
    return response.json()


st.set_page_config(page_title="AI Monitoring Platform", layout="wide")
st.title("AI Monitoring Platform")
st.caption(f"API cible : {API_BASE_URL}")

if "token" not in st.session_state:
    st.session_state["token"] = None
if "user" not in st.session_state:
    st.session_state["user"] = None

if st.session_state["token"] is None:
    st.subheader("Connexion")
    with st.form("login_form"):
        username = st.text_input("Utilisateur", value="admin")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter")
    if submitted:
        try:
            response = httpx.post(
                f"{API_BASE_URL}/api/v1/auth/login",
                json={"username": username, "password": password},
                timeout=5.0,
            )
            if response.status_code == 401:
                st.error("Identifiants invalides.")
            else:
                response.raise_for_status()
                data = response.json()
                st.session_state["token"] = data["access_token"]
                st.session_state["user"] = data["user"]
                st.rerun()
        except Exception as exc:
            st.error(f"Echec de connexion : {exc}")
    st.stop()

user = st.session_state["user"]
st.sidebar.write(f"Connecté : **{user['username']}** ({user['role']})")
if st.sidebar.button("Se déconnecter"):
    st.session_state["token"] = None
    st.session_state["user"] = None
    st.rerun()

if st.button("Rafraichir"):
    st.rerun()

try:
    overall = api_get("/api/v1/health/overall")
except Exception as exc:
    st.error(f"Impossible de contacter l'API : {exc}")
    st.stop()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Services", overall["total_services"])
col2.metric("Sains", overall["healthy_services"])
col3.metric("En panne", overall["unhealthy_services"])
col4.metric("Alertes ouvertes", overall["open_alerts"])

status = overall["overall_status"]
if status == "healthy":
    st.success(f"Etat global : {status}")
elif status == "degraded":
    st.warning(f"Etat global : {status}")
elif status == "unhealthy":
    st.error(f"Etat global : {status}")
else:
    st.info(f"Etat global : {status}")

st.subheader("Services")
try:
    services = api_get("/api/v1/services")
except Exception as exc:
    st.error(f"Erreur chargement services : {exc}")
    services = []

if not services:
    st.info("Aucun service enregistre. Executez : python scripts\\seed.py")
else:
    st.dataframe(pd.DataFrame(services), use_container_width=True)

    labels = {f"{s['id']} - {s['name']}": s for s in services}
    selected_label = st.selectbox("Selectionner un service", list(labels.keys()))
    selected = labels[selected_label]

    st.subheader(f"Metriques recentes - {selected['name']}")
    try:
        metrics = api_get(f"/api/v1/services/{selected['id']}/metrics?limit=50")
    except Exception as exc:
        st.error(f"Erreur chargement metriques : {exc}")
        metrics = []

    if not metrics:
        st.info("Aucune metrique collectee pour le moment.")
    else:
        df = pd.DataFrame(metrics)
        latest = metrics[0]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Requetes totales", latest["requests_total"])
        m2.metric("Taux d'erreur", f"{latest['error_rate']:.4f}")
        m3.metric("Latence moyenne (ms)", f"{latest['latency_avg_ms']:.2f}")
        m4.metric("Latence P95 (ms)", f"{latest['latency_p95_ms']:.2f}")

        chart_df = df.sort_values("timestamp").copy()
        chart_df["timestamp"] = pd.to_datetime(chart_df["timestamp"])
        chart_df = chart_df.set_index("timestamp")
        st.line_chart(chart_df[["error_rate", "latency_avg_ms", "latency_p95_ms"]])
        st.dataframe(
            df[
                [
                    "timestamp",
                    "status",
                    "requests_total",
                    "errors_total",
                    "error_rate",
                    "latency_avg_ms",
                    "latency_p95_ms",
                    "predictions_total",
                    "availability",
                ]
            ],
            use_container_width=True,
        )

st.subheader("Alertes ouvertes")
try:
    alerts = api_get("/api/v1/alerts?status=open")
except Exception as exc:
    st.error(f"Erreur chargement alertes : {exc}")
    alerts = []

if not alerts:
    st.success("Aucune alerte ouverte.")
else:
    for alert in alerts:
        st.warning(
            f"[{alert['severity']}] {alert['message']} "
            f"(observe={alert['observed_value']}, seuil={alert['threshold_value']})"
        )
        if st.button("Cloturer l'alerte", key=f"close-{alert['id']}"):
            try:
                api_patch(f"/api/v1/alerts/{alert['id']}", {"status": "closed"})
                st.rerun()
            except Exception as exc:
                st.error(f"Erreur cloture alerte : {exc}")