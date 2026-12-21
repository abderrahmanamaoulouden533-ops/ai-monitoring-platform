# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Étape 2/10 - premier service IA simulé.

## Démarrage rapide (Windows)

    scripts\setup_env.bat
    scripts\run_api.bat

Puis ouvrir http://localhost:8000/health et http://localhost:8000/docs.

## Service IA simulé A

    scripts\run_service_a.bat

Ou :

    uvicorn simulated_services.service_a.main:app --reload --port 8101

Endpoints : `http://localhost:8101/health`, `/metrics`, `/predict`, `/docs`.
Voir `docs/simulated_service_a.md` pour l'injection de pannes.

## Tests

    pytest

## Démarrage rapide (Linux / macOS)

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    pip install -r requirements-dev.txt
    cp .env.example .env
    uvicorn app.main:app --reload --port 8000