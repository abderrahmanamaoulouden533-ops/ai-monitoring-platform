# Contrat d'API - v1

Base : `/api/v1`. Auth : JWT Bearer (etape 5).

## Authentification

| Methode | Endpoint | Description | Etape |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Retourne un JWT (`access_token`, `user`) | 5 |
| GET | `/api/v1/auth/me` | Profil courant (Bearer requis) | 5 |

## Services

| Methode | Endpoint | Role requis | Description | Etape |
|---|---|---|---|---|
| POST | `/api/v1/services` | admin | Creer (201, 409 si doublon) | 4 |
| GET | `/api/v1/services` | viewer+ | Lister (filtre `enabled`) | 3 / 4 |
| GET | `/api/v1/services/{id}` | viewer+ | Detail (404 si inconnu) | 4 |
| PATCH | `/api/v1/services/{id}` | admin | Modifier | 4 |
| DELETE | `/api/v1/services/{id}` | admin | Supprimer (204, cascade) | 4 |
| GET | `/api/v1/services/{id}/metrics` | viewer+ | Metriques d'un service | 3 |

## Alertes et sante

| Methode | Endpoint | Role requis | Description | Etape |
|---|---|---|---|---|
| GET | `/api/v1/alerts` | viewer+ | Lister (filtres `status`, `service_id`, `severity`, `metric_name`, `since`, `until`) ; chaque element inclut `type` (`threshold` ou `anomaly`) | 3 / 6 / 7 |
| PATCH | `/api/v1/alerts/{id}` | viewer+ | Transition de statut (`open`/`acknowledged`/`ignored`/`closed`) | 3 / 6 |
| GET | `/api/v1/health/overall` | viewer+ | Sante globale | 3 |

Transitions autorisees :

- `open` -> `acknowledged`, `ignored`, `closed`
- `acknowledged` -> `closed`, `ignored`, `open`
- `ignored` -> `open`, `closed`
- `closed` -> `open`

Toute transition interdite renvoie `409`.

### Types d'alertes (`type`)

Chaque alerte retournee par `GET /api/v1/alerts` contient un champ `type` :

- `threshold` : seuil fixe configure (ex. `error_rate > 0.05`, `latency_p95_ms > 40.0`, ou indisponibilite).
- `anomaly` : detection data-driven (z-score glissant, deviation relative sur baseline constante, ou Isolation Forest). Le champ `message` contient l'explication lisible (baseline, ecarts-types ou score), `observed_value` la valeur courante et `threshold_value` la moyenne de baseline.

Le filtrage par `type` (`threshold` / `anomaly`) est expose dans l'interface Streamlit (filtrage cote client).

## Audit

| Methode | Endpoint | Role requis | Description | Etape |
|---|---|---|---|---|
| GET | `/api/v1/audit-logs` | admin | Journal des actions sensibles | 6 |

## Meta

| Methode | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/health` | public | Liveness de la plateforme |

## Format des erreurs

Toutes les erreurs renvoient un JSON structure avec `detail` et `code`.

Codes : `VALIDATION_ERROR` (422), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `NOT_FOUND` (404), `CONFLICT` (409), `RATE_LIMITED` (429), `INTERNAL_ERROR` (500).

## Limitation de requetes

- Middleware en memoire, cle `(client IP, methode, chemin)`.
- Defaut : 120 requetes / 60 s, configurable via `.env`.
- Depassement : HTTP 429 avec `Retry-After`.
- `/health` et documentation exclus.
- Limite : non distribue.

## Temps de reponse

- En-tete `X-Process-Time-Ms` sur chaque reponse.
- Avertissement log si duree > `SLOW_REQUEST_THRESHOLD_MS`.
