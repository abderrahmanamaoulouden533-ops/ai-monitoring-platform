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
| GET | `/api/v1/alerts` | viewer+ | Lister (filtres `status`, `service_id`, `severity`, `metric_name`, `since`, `until`) | 3 / 6 |
| PATCH | `/api/v1/alerts/{id}` | viewer+ | Transition de statut (`open`/`acknowledged`/`ignored`/`closed`) | 3 / 6 |
| GET | `/api/v1/health/overall` | viewer+ | Sante globale | 3 |

Transitions autorisees :

- `open` -> `acknowledged`, `ignored`, `closed`
- `acknowledged` -> `closed`, `ignored`, `open`
- `ignored` -> `open`, `closed`
- `closed` -> `open`

Toute transition interdite renvoie `409`.

## Audit

| Methode | Endpoint | Role requis | Description | Etape |
|---|---|---|---|---|
| GET | `/api/v1/audit-logs` | admin | Journal des actions sensibles | 6 |

## Meta

| Methode | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/health` | public | Liveness de la plateforme |
