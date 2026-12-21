# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Etape 3/10 - tranche verticale minimale (collecte, SQLite, Streamlit, alerte simple).

## Installation

    scripts\setup_env.bat

## Demarrage complet (3 terminaux, venv active dans chacun)

Terminal 1 - service IA simule A :

    uvicorn simulated_services.service_a.main:app --reload --port 8101

Terminal 2 - API de monitoring :

    python scripts\seed.py
    uvicorn app.main:app --reload --port 8000

Terminal 3 - interface Streamlit :

    streamlit run ui\streamlit_app.py --server.port 8501

Puis ouvrir http://localhost:8501.

Pour accelerer la collecte en demo, modifier `.env` :

    COLLECTOR_INTERVAL_SECONDS=5

## Declencher une alerte de demonstration

Injecter une panne sur service A :

    Invoke-RestMethod -Method Post -Uri http://localhost:8101/_admin/fault -ContentType "application/json" -Body '{"down":true}'

Attendre un cycle de collecte, consulter Streamlit, puis arreter la panne :

    Invoke-RestMethod -Method Post -Uri http://localhost:8101/_admin/fault/reset

## Tests

    pytest