# Contrat d'API - v1

Base : `/api/v1`. Auth : JWT Bearer (a partir de l'etape 5).

| Methode | Endpoint | Description | Etape |
|---|---|---|---|
| GET | `/health` (hors v1) | Liveness de la plateforme | 1 |
| POST | `/api/v1/services` | Enregistrer un service (201, 409 si doublon) | 4 |
| GET | `/api/v1/services` | Lister les services (filtre `enabled`) | 3 / 4 |
| GET | `/api/v1/services/{id}` | Detail d'un service (404 si inconnu) | 4 |
| PATCH | `/api/v1/services/{id}` | Modifier un service (409 si doublon de nom) | 4 |
| DELETE | `/api/v1/services/{id}` | Supprimer un service (204, cascade) | 4 |
| GET | `/api/v1/services/{id}/metrics` | Metriques d'un service | 3 |
| GET | `/api/v1/health/overall` | Sante globale | 3 |
| GET | `/api/v1/alerts` | Lister les alertes | 3 / 6 |
| PATCH | `/api/v1/alerts/{id}` | Confirmer / ignorer / cloturer | 3 / 6 |
| GET | `/api/v1/metrics/summary` | Agregats tableau de bord | 8 |

Routes ajoutees (a signaler) : `/api/v1/auth/login` (etape 5).
