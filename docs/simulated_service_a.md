# Service IA simulé A

Lancé sur `http://localhost:8101` avec :

    uvicorn simulated_services.service_a.main:app --reload --port 8101

## Endpoints

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/health` | État du service (200 healthy, 503 si panne injectée) |
| GET | `/metrics` | Métriques JSON |
| POST | `/predict` | Prédiction Iris + confiance |
| POST | `/_admin/fault` | Injecter latence / erreurs / panne |
| POST | `/_admin/fault/reset` | Réinitialiser les pannes |
| POST | `/_admin/metrics/reset` | Réinitialiser les compteurs |

## Exemples

    curl.exe -s http://localhost:8101/health
    curl.exe -s http://localhost:8101/metrics
    curl.exe -s -X POST http://localhost:8101/predict -H "Content-Type: application/json" -d '{"features":[5.1,3.5,1.4,0.2]}'

Injection d'erreurs :

    curl.exe -s -X POST http://localhost:8101/_admin/fault -H "Content-Type: application/json" -d '{"error_rate":1.0}'
    curl.exe -s -X POST http://localhost:8101/_admin/fault/reset

Injection de panne :

    curl.exe -s -X POST http://localhost:8101/_admin/fault -H "Content-Type: application/json" -d '{"down":true}'
    curl.exe -s -X POST http://localhost:8101/_admin/fault/reset

## Limites

- Modèle Iris de démonstration : score de confiance indicatif, pas une certitude.
- Les routes `/_admin/*` sont destinées à la démo et aux tests ; elles devront être protégées ou désactivées en production.
- `error_rate` compte les réponses 5xx sur les requêtes suivies ; les 4xx de validation ne sont pas comptées comme pannes.
- `/metrics` est exclu des compteurs pour ne pas fausser `requests_total`.