# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Etape 1/10 - squelette du projet.

## Demarrage rapide (Windows)

    scripts\setup_env.bat
    scripts\run_api.bat

Puis ouvrir http://localhost:8000/health et http://localhost:8000/docs.

## Demarrage rapide (Linux / macOS)

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    pip install -r requirements-dev.txt
    cp .env.example .env
    uvicorn app.main:app --reload --port 8000

## Tests

    pytest
