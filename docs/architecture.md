# Architecture

## Vue en couches

Streamlit (UI) -> FastAPI (API + auth + validation) -> Services metier
(collector, alert engine, anomaly detector) -> SQLAlchemy -> SQLite.
Les services IA simules sont des processus FastAPI separes, interroges
par le collecteur via HTTP.

## Choix techniques

- **FastAPI** : validation Pydantic, OpenAPI auto, `async` pour le collecteur.
- **SQLAlchemy 2.x + SQLite** : prototype, migration PostgreSQL possible.
- **Collecteur asyncio** dans le `lifespan` FastAPI + `httpx.AsyncClient`.
- **JWT HS256** + bcrypt (etape 5).
- **Rate limiting** : `slowapi`, en memoire - limite documentee.
- **Detection d'anomalies** : 3-sigma puis IsolationForest, evaluee sur
  anomalies injectees et etiquetees.

## Modele de donnees (prevu, etape 3 et suivantes)

Tables : `users`, `services`, `health_checks`, `metrics`, `alerts`,
`anomaly_scores`, `audit_logs`.

## Hors perimetre

Prometheus, Grafana, ELK, Jaeger, Kubernetes, Kafka, PostgreSQL (extension).
