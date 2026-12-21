# Service IA simule B

Lance sur `http://localhost:8102` avec :

    uvicorn simulated_services.service_b.main:app --reload --port 8102

## Role

Classification de texte `spam` / `ham` avec un pipeline embarque
`TfidfVectorizer` + `LogisticRegression` entraine sur un petit corpus interne.

## Endpoints

| Methode | Endpoint | Description |
|---|---|---|
| GET | `/health` | Etat du service (200 healthy, 503 si panne injectee) |
| GET | `/metrics` | Metriques JSON (meme contrat que service A) |
| POST | `/predict` | Classification de texte + confiance |
| POST | `/_admin/fault` | Injecter latence / erreurs / panne |
| POST | `/_admin/fault/reset` | Reinitialiser les pannes |
| POST | `/_admin/metrics/reset` | Reinitialiser les compteurs |

## Exemple de prediction

    Invoke-RestMethod -Method Post -Uri http://localhost:8102/predict `
      -ContentType "application/json" `
      -Body '{"text":"Gagnez un smartphone gratuitement en cliquant ici"}'

## Limites

- Modele d'entrainement jouet (20 phrases) : score de confiance indicatif.
- Routes `/_admin/*` reservees a la demo et aux tests.
