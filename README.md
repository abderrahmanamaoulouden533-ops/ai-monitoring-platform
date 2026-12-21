# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Etape 4/10 - registre multi-services et second service IA simule.

## Installation

    scripts\setup_env.bat

## Demarrage complet (4 terminaux, venv active dans chacun)

Terminal 1 - service IA simule A (Iris) :

    uvicorn simulated_services.service_a.main:app --reload --port 8101

Terminal 2 - service IA simule B (spam/ham) :

    uvicorn simulated_services.service_b.main:app --reload --port 8102

Terminal 3 - API de monitoring :

    python scripts\seed.py
    uvicorn app.main:app --reload --port 8000

Terminal 4 - interface Streamlit :

    streamlit run ui\streamlit_app.py --server.port 8502

Puis ouvrir http://localhost:8502.

## Exemple CRUD via PowerShell

Creer un service :

    Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/services `
      -ContentType "application/json" `
      -Body '{"name":"service_c","base_url":"http://localhost:8103"}'

Modifier :

    Invoke-RestMethod -Method Patch -Uri http://localhost:8000/api/v1/services/3 `
      -ContentType "application/json" `
      -Body '{"enabled":false}'

Supprimer :

    Invoke-RestMethod -Method Delete -Uri http://localhost:8000/api/v1/services/3

## Tests

    pytest
