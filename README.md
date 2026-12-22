# AI Monitoring Platform

Mini-Projet 17 - Plateforme de monitoring et de supervision des services IA
EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027

## Auteurs
- Abderrahmane Amaoulouden
- Ahmed Slimi

## Statut
Etape 9/10 - moteur d'alertes complet + detection d'anomalies data-driven (z-score, deviation relative, Isolation Forest) et UI explicable avec filtres par type.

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

## Composant intelligent - detection d'anomalies

En complement des seuils fixes (`type="threshold"`), le service `app/services/anomaly.py` produit des alertes data-driven (`type="anomaly"`) sur les metriques `latency_avg_ms`, `latency_p95_ms` et `error_rate`.

Trois mecanismes complementaires :

1. **Z-score glissant** : compare la valeur courante a la moyenne et l'ecart-type des `BASELINE_WINDOW=60` dernieres mesures (minimum `MIN_BASELINE=5`). Declenche `warning` si `|z| >= 3.0`, `high` si `|z| >= 5.0`.
2. **Deviation relative** : si la baseline est constante (`std == 0`), compare l'ecart relatif a la moyenne (`>= 50%` warning, `>= 100%` high).
3. **Isolation Forest** : si l'historique contient au moins 30 mesures, un modele `IsolationForest(contamination=0.05, n_estimators=100, random_state=42)` signale les valeurs hors-distribution.

Chaque alerte `anomaly` contient un message explicable (valeur observee, baseline moyenne/ecart-type, z-score ou score d'anomalie, taille d'echantillon) et est affichee dans Streamlit avec un badge `[ANOMALY]` (encadre bleu), distinct des alertes `[THRESHOLD]` (encadre orange). Un filtre permet d'isoler `threshold`, `anomaly` ou `all`.

| Parametre | Valeur | Role |
|---|---|---|
| `MIN_BASELINE` | 5 | Nombre minimal de mesures avant de calculer un z-score |
| `BASELINE_WINDOW` | 60 | Fenetre glissante des mesures historiques |
| `Z_SCORE_WARN` | 3.0 | Seuil de declenchement `warning` |
| `Z_SCORE_HIGH` | 5.0 | Seuil de declenchement `high` |
| `REL_DEV_WARN` | 0.5 | Seuil de deviation relative (`std == 0`) |
| `REL_DEV_HIGH` | 1.0 | Seuil haut de deviation relative |
| `MIN_SAMPLES_FOR_IFOREST` | 30 | Taille minimale pour Isolation Forest |
| `IFOREST_CONTAMINATION` | 0.05 | Proportion attendue d'anomalies |

Limites :

- Le score d'anomalie n'est pas une certitude : une valeur signalee doit etre verifiee par un operateur.
- En debut de vie d'un service (`n < MIN_BASELINE`), aucune alerte n'est emise (cold start).
- Une baseline non representative (pic persistant, changement legitime de charge) peut produire des faux positifs ou masquer une derive.
- Les seuils `Z_SCORE_WARN`, `Z_SCORE_HIGH`, `REL_DEV_WARN` et `IFOREST_CONTAMINATION` sont des valeurs de depart a calibrer sur des donnees reelles.

Demonstration rapide de l'UI :

- Se connecter sur `http://localhost:8502`, section **Alertes** : regler `Filtrer par statut = open` et `Filtrer par type de detection = all` pour voir les deux badges.
- Injecter une latence sur service A :

    Invoke-RestMethod -Method Post -Uri http://localhost:8101/_admin/fault -ContentType "application/json" -Body '{"latency_ms": 50}'

attendre un cycle (~15 s), rafraichir Streamlit, puis reinitialiser :

    Invoke-RestMethod -Method Post -Uri http://localhost:8101/_admin/fault/reset

## Tests

    pytest -q

La suite inclut `tests/test_step7_anomaly.py` (z-score, deviation relative, Isolation Forest, auto-cloture et integration collecteur).

## Etape 9 - qualite, securite et performance

- Rate limiting en memoire (120 req/min par defaut, configurable via `.env`), HTTP 429 + `Retry-After`.
- Erreurs JSON structurees (`detail`, `code`) pour 401/403/404/409/422/429/500.
- En-tete `X-Process-Time-Ms` sur chaque reponse, log des requetes lentes.
- Script de mesure : `python scripts\benchmark.py` (API demarree).
- Tests : `pytest` (77 tests attendus).

Voir `docs/step9_quality.md`.
