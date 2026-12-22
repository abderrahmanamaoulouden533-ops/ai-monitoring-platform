# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

**Auteurs :** Abderrahmane Amaoulouden, Ahmed Slimi

**Statut :** Etape 10/10 - projet finalise (code, tests, documentation, scenario de demo).

---

## Documentation

- `docs/report.md` : rapport technique complet (architecture, IA, securite, perfs, limites).
- `docs/demo_script.md` : scenario de demonstration pas-a-pas (5-7 min).
- `docs/defense_qa.md` : preparation soutenance (pitch + questions/reponses).
- `docs/api_contract.md` : contrat d'API v1.
- `docs/step9_quality.md` : rate limiting, erreurs structurees, performance.
- `docs/simulated_service_a.md`, `docs/simulated_service_b.md` : services simules.

---

## Installation

    scripts\setup_env.bat

Le fichier `.env` est copie depuis `.env.example`. Ajustez si besoin les mots de passe seed,
seuils d'alerte et parametres de rate limiting.

---

## Comptes seed (par defaut dans `.env`)

- `admin` / `admin-change-me` (role `admin`)
- `viewer` / `viewer-change-me` (role `viewer`)

A changer avant toute demonstration publique.

---

## Demarrage complet

Option 1 - tout lancer dans 4 fenetres separees :

    scripts\start_all.ps1

Puis initialiser la base si ce n'est pas deja fait :

    python scripts\seed.py

Option 2 - manuel (4 terminaux, venv active dans chacun) :

Terminal 1 - Service A (Iris) :

    uvicorn simulated_services.service_a.main:app --reload --port 8101

Terminal 2 - Service B (spam/ham) :

    uvicorn simulated_services.service_b.main:app --reload --port 8102

Terminal 3 - API de monitoring :

    uvicorn app.main:app --reload --port 8000

Terminal 4 - Streamlit :

    streamlit run ui\streamlit_app.py --server.port 8502

Ouvrir http://localhost:8502 (Streamlit) et http://localhost:8000/docs (Swagger).

---

## Injection de pannes (demo)

    scripts\inject_fault.ps1 -Service a -Action down
    scripts\inject_fault.ps1 -Service a -Action latency -Value 50
    scripts\inject_fault.ps1 -Service a -Action error -Value 1.0
    scripts\inject_fault.ps1 -Service a -Action reset
    scripts\inject_fault.ps1 -Service a -Action metrics-reset

---

## Tests et performance

    pytest
    python scripts\benchmark.py

Resultat attendu : 77 tests verts ; benchmark sous 15 ms sur les endpoints cles.

---

## Securite et qualite

- JWT HS256, roles `admin`/`viewer`, secrets dans `.env` non versionne.
- Rate limiting 120 req/min (configurable), HTTP 429 + `Retry-After`.
- Erreurs JSON structurees (`detail`, `code`) pour 401/403/404/409/422/429/500.
- En-tete `X-Process-Time-Ms` sur chaque reponse, log des requetes lentes.

---

## Livrables finaux

- `deliverables/Rapport_Mini_Projet_17_Abderrahman_Amaoulouden_Ahmed_Slimi.pdf` — rapport technique complet
- `deliverables/Soutenance_Mini_Projet_17_Abderrahman_Amaoulouden_Ahmed_Slimi.pptx` — support de soutenance
