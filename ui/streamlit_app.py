"""Streamlit dashboard with JWT authentication and alert lifecycle actions."""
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
    st.error("Session expiree. Veuillez vous reconnecter.")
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
st.sidebar.write(f"Connecte : **{user['username']}** ({user['role']})")
if st.sidebar.button("Se deconnecter"):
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

st.subheader("Alertes")

col_f1, col_f2 = st.columns(2)
with col_f1:
    status_filter = st.selectbox(
        "Filtrer par statut",
        ["open", "acknowledged", "ignored", "closed", "all"],
        index=0,
    )
with col_f2:
    type_filter = st.selectbox(
        "Filtrer par type de detection",
        ["all", "threshold", "anomaly"],
        index=0,
        help="threshold = seuil fixe, anomaly = detection data-driven (z-score / Isolation Forest)",
    )

alerts_path = (
    "/api/v1/alerts?limit=200"
    if status_filter == "all"
    else f"/api/v1/alerts?status={status_filter}&limit=200"
)
try:
    alerts = api_get(alerts_path)
except Exception as exc:
    st.error(f"Erreur chargement alertes : {exc}")
    alerts = []

# Filtrage client-side par type (l'API ne supporte pas encore ce filtre)
if type_filter != "all":
    alerts = [a for a in alerts if a.get("type") == type_filter]

if not alerts:
    st.success("Aucune alerte pour ce filtre.")
else:
    actions_by_status = {
        "open": [
            ("Acquitter", "acknowledged"),
            ("Ignorer", "ignored"),
            ("Cloturer", "closed"),
        ],
        "acknowledged": [
            ("Cloturer", "closed"),
            ("Ignorer", "ignored"),
            ("Rouvrir", "open"),
        ],
        "ignored": [
            ("Rouvrir", "open"),
            ("Cloturer", "closed"),
        ],
        "closed": [
            ("Rouvrir", "open"),
        ],
    }

    TYPE_BADGES = {
        "threshold": "THRESHOLD",
        "anomaly": "ANOMALY",
    }

    service_names = {s["id"]: s["name"] for s in services}

    for alert in alerts:
        alert_type = alert.get("type", "unknown")
        badge = TYPE_BADGES.get(alert_type, alert_type.upper())
        svc_name = service_names.get(
            alert.get("service_id"), f"service#{alert.get('service_id')}"
        )
        header = (
            f"[{badge}] [{alert['severity']}] ({alert['status']}) "
            f"{svc_name} / {alert['metric_name']}"
        )
        body = alert["message"]

        if alert_type == "anomaly":
            st.info(f"**{header}**")
        else:
            st.warning(f"**{header}**")
        st.write(body)
        st.caption(
            f"observe={alert['observed_value']} | "
            f"seuil/baseline={alert['threshold_value']}"
        )

        cols = st.columns(len(actions_by_status.get(alert["status"], [])))
        for idx, (label, target_status) in enumerate(
            actions_by_status.get(alert["status"], [])
        ):
            with cols[idx]:
                if st.button(
                    label,
                    key=f"{alert['id']}-{target_status}",
                ):
                    try:
                        api_patch(
                            f"/api/v1/alerts/{alert['id']}",
                            {"status": target_status},
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Erreur transition alerte : {exc}")
