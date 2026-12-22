# Rapport technique — Plateforme de monitoring et de supervision des services IA

**Mini-Projet 17** — EMSI Rabat — 5IIR- IADATA1 — Pr. Yassine Rhazali — Année universitaire 2026–2027

**Auteurs :** Abderrahmane Amaoulouden, Ahmed Slimi

---

## 1. Contexte et problématique

Une équipe exploite plusieurs services d'IA (classification tabulaire, classification de texte) sans
visibilité consolidée sur leur santé, leur latence, leur taux d'erreur, leur disponibilité et le
volume de prédictions. Les dégradations sont détectées tardivement et sans historique.

La plateforme répond à trois besoins :
1. **Collecter** périodiquement les métriques de services IA externes.
2. **Stocker et historiser** ces mesures dans une base relationnelle.
3. **Alerter** (seuils + détection d'anomalies) et **visualiser** l'état dans une interface.

---

## 2. Architecture

### 2.1 Vue en couches

    Streamlit (UI) 
        -> API FastAPI (v1) [JWT, rôles, rate limiting, erreurs structurées]
        -> Services métier (collector, alert engine, anomaly detection, audit)
        -> SQLAlchemy 2.x -> SQLite
    Services IA simulés (FastAPI) : service_a (8101), service_b (8102)
        <- interrogés par le collecteur via HTTP (/health, /metrics)

### 2.2 Choix technologiques

| Brique | Technologie | Justification |
|---|---|---|
| Backend / API | FastAPI | Validation Pydantic, OpenAPI automatique, `async` pour le collecteur |
| Interface | Streamlit | Prototypage rapide, exigé par le sujet |
| Base de données | SQLite + SQLAlchemy 2.x | Prototype léger, migration PostgreSQL possible sans réécrire le domaine |
| Collecte | Tâche `asyncio` dans le `lifespan` + `httpx.AsyncClient` | Mono-processus, arrêt propre |
| Authentification | JWT HS256 (`PyJWT`) + hachage `bcrypt` | Standard, sans dépendance fragile (`passlib` écarté) |
| Détection d'anomalies | z-score glissant, déviation relative, Isolation Forest (`scikit-learn`) | Approche non supervisée + référence interprétable |
| Tests | `pytest` + `TestClient` + `MockTransport` | Reproductible, sans réseau |
| Qualité / perf | Middleware rate limiting, erreurs structurées, `X-Process-Time-Ms`, benchmark | Couvre les exigences transverses |

### 2.3 Modèle de données

- `users` : comptes (`username`, `hashed_password`, `role` ∈ `admin`/`viewer`, `is_active`).
- `services` : registre (`name`, `base_url`, `enabled`, `service_type`).
- `health_checks` : résultats `/health` (`status`, `http_status`, `latency_ms`, `error_message`).
- `metrics` : échantillons (`requests_total`, `errors_total`, `error_rate`, `latency_avg_ms`, `latency_p95_ms`, `predictions_total`, `availability`, `status`).
- `alerts` : alertes (`type`, `metric_name`, `severity`, `observed_value`, `threshold_value`, `status`, `resolved_at`, `resolved_by`).
- `audit_logs` : journal des actions sensibles (`username`, `action`, `entity`, `entity_id`, `details`).

---

## 3. Composant intelligent

### 3.1 Services IA simulés

- **Service A (`8101`)** : classification Iris (`StandardScaler` + `LogisticRegression` embarqué via
  `load_iris`), endpoint `POST /predict`, réponse avec classe, confiance et disclaimer.
- **Service B (`8102`)** : classification de texte spam/ham (`TfidfVectorizer` + `LogisticRegression`
  sur corpus interne), endpoint `POST /predict`.
- Les deux exposent `/health`, `/metrics` (même contrat JSON) et `/_admin/fault` pour injecter
  latence, erreurs ou panne totale.

### 3.2 Détection d'anomalies sur les métriques

Le module `app/services/anomaly.py` combine :
- **z-score glissant** sur une fenêtre d'échantillons,
- **déviation relative** par rapport à la moyenne de la fenêtre,
- **Isolation Forest** pour capter les profils multivariés.

Les alertes de type `anomaly` sont stockées dans la même table `alerts` (champ `type`), ce qui permet
un filtrage unifié dans l'UI et l'API.

### 3.3 Évaluation et limites

L'évaluation repose sur des anomalies **injectées et étiquetées** (fenêtres temporelles de panne/latence
et tests dédiés `tests/test_step7_anomaly.py`). Pour obtenir les métriques exactes (précision, rappel,
F1) sur la machine cible, exécuter de manière reproductible :

    pytest tests/test_step7_anomaly.py -v

Limites assumées :
- détection non supervisée : la qualité dépend de la fenêtre de préchauffage et des données injectées ;
- un score d'anomalie n'est pas une certitude : il déclenche une vérification humaine ;
- les services cibles sont simulés localement, pas des services de production.

---

## 4. Moteur d'alertes et cycle de vie

- **Seuils configurables** (`.env`) : `error_rate`, `latency_avg_ms`, `latency_p95_ms`, `availability`.
- **Déduplication** : une alerte active unique par `(service_id, metric_name)`.
- **Auto-résolution** : quand la métrique repasse sous le seuil (ou que le service redevient sain),
  l'alerte passe à `closed` avec `resolved_by = "system"`.
- **Transitions contrôlées** (`409` si interdite) :
  - `open -> acknowledged | ignored | closed`
  - `acknowledged -> closed | ignored | open`
  - `ignored -> open | closed`
  - `closed -> open`
- **Audit** : chaque login, CRUD service et transition d'alerte est journalisé dans `audit_logs`.

---

## 5. Sécurité et qualité

- **JWT HS256** signé avec `JWT_SECRET_KEY` (`.env` non versionné) ; `access_token` expirant.
- **Rôles** : `admin` (CRUD services, audit) et `viewer` (lectures + transitions d'alertes).
- **Secrets** : `.env` ignoré par Git ; seul `.env.example` est versionné.
- **Validation** : schémas Pydantic + validation d'URL et de champs.
- **Erreurs structurées** : JSON uniforme `{"detail", "code"}` pour 401/403/404/409/422/429/500.
- **Rate limiting** : middleware en mémoire, 120 req/min par défaut, HTTP 429 + `Retry-After`.
- **Performance** : en-tête `X-Process-Time-Ms`, log des requêtes lentes (> 500 ms).

### Résultats du benchmark (`scripts/benchmark.py`)

| Endpoint | Moyenne (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|
| `GET /health` | 3.11 | 2.73 | 13.49 |
| `GET /api/v1/health/overall` | 6.84 | 7.94 | 13.39 |
| `GET /api/v1/services` | 6.94 | 8.31 | 8.85 |
| `GET /api/v1/alerts?status=open&limit=50` | 6.83 | 8.46 | 14.92 |

---

## 6. Tests

Suite `pytest` : **77 tests** couvrant :
- services simulés A et B (santé, métriques, prédictions, injection de pannes),
- collecteur, persistance SQLite, déduplication et auto-résolution d'alertes,
- CRUD services (validation, conflits, cascade),
- authentification JWT et contrôle des rôles (`401`/`403`),
- cycle de vie des alertes et filtres,
- détection d'anomalies,
- rate limiting, erreurs structurées et en-tête de temps de réponse.

Commande de vérification :

    pytest

---

## 7. Limites et perspectives

**Limites :**
- Collecte par polling (pas de push) ; SQLite adaptée au prototype mais pas à un fort volume.
- Rate limiting et file d'attente en mémoire : non distribués en multi-processus.
- JWT sans révocation immédiate (durée de vie limitée à 60 min par défaut).
- Services IA simulés avec petits corpus (Iris, 20 phrases spam/ham) : confiance indicative.
- Pas de Prometheus/Grafana/OpenTelemetry (hors périmètre du mini-projet).

**Perspectives :**
- Migration PostgreSQL + collecte distribuée.
- Rate limiting et état partagé via Redis.
- Rafraîchissement et révocation des jetons.
- Modèles IA réels avec monitoring de dérive (data drift).
