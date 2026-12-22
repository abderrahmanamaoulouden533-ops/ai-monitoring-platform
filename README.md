# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Etape 5/10 - authentification JWT et roles admin/viewer.

## Installation

    scripts\setup_env.bat

## Comptes seed (definis dans .env)

- `admin` / `admin-change-me` (role admin)
- `viewer` / `viewer-change-me` (role viewer)

Changer ces valeurs dans `.env` avant toute demonstration publique.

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

Puis ouvrir http://localhost:8502, se connecter avec `admin` ou `viewer`.

## Exemple d'appel API (PowerShell)

    $login = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/auth/login `
      -ContentType "application/json" `
      -Body '{"username":"admin","password":"admin-change-me"}'

    $headers = @{ Authorization = "Bearer $($login.access_token)" }

    Invoke-RestMethod -Uri http://localhost:8000/api/v1/health/overall -Headers $headers

## Tests

    pytest