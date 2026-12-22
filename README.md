# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Etape 6/10 - moteur d'alertes complet (multi-seuils, auto-resolution, cycle de vie, audit).

## Installation

    scripts\setup_env.bat

## Comptes seed (definis dans .env)

- `admin` / `admin-change-me` (role admin)
- `viewer` / `viewer-change-me` (role viewer)

## Demarrage complet (4 terminaux, venv active dans chacun)

Terminal 1 - service IA simule A :

    uvicorn simulated_services.service_a.main:app --reload --port 8101

Terminal 2 - service IA simule B :

    uvicorn simulated_services.service_b.main:app --reload --port 8102

Terminal 3 - API de monitoring :

    python scripts\seed.py
    uvicorn app.main:app --reload --port 8000

Terminal 4 - Streamlit :

    streamlit run ui\streamlit_app.py --server.port 8502

Puis ouvrir http://localhost:8502 et se connecter.

## Seuils d'alerte (.env)

- `ALERT_ERROR_RATE_THRESHOLD=0.05`
- `ALERT_LATENCY_AVG_MS_THRESHOLD=20.0`
- `ALERT_LATENCY_P95_MS_THRESHOLD=40.0`
- disponibilite < 1.0 -> alerte critique `availability`

## Scenario de demo auto-resolution

1. Injecter une panne sur service A :

    Invoke-RestMethod -Method Post -Uri http://localhost:8101/_admin/fault -ContentType "application/json" -Body '{"down":true}'

2. Attendre un cycle (~15 s), rafraichir Streamlit : alerte `availability` ouverte.
3. Retablir le service :

    Invoke-RestMethod -Method Post -Uri http://localhost:8101/_admin/fault/reset

4. Attendre un cycle : l'alerte est automatiquement cloturee (`resolved_by = system`).

Pour la latence : injecter `{"latency_ms": 50}`, attendre un cycle, puis reset + `POST /_admin/metrics/reset` sur le service pour faire retomber la moyenne sous le seuil et declencher l'auto-cloture.

## Tests

    pytest
