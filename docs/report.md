# Rapport technique - Plateforme de monitoring et supervision des services IA

Mini-Projet 17 - EMSI Rabat - 5IIR- IADATA1 - Pr. Yassine Rhazali - 2026-2027
Auteurs : Abderrahmane Amaoulouden, Ahmed Slimi

## 1. Comprehension du probleme

La plateforme supervise plusieurs services d'IA exposes en HTTP. Elle collecte periodiquement leurs metriques (`/metrics`), surveille leur sante (`/health`), declenche des alertes (seuils fixes + detection d'anomalies data-driven), et expose une interface Streamlit pour les operations (consultation, acquittement, cloture).

## 2. Architecture

- **Services IA simules** (`simulated_services/service_a`, `service_b`) : FastAPI sur ports 8101/8102, injection de fautes (`/_admin/fault`).
- **API de monitoring** (`app/main.py`, FastAPI sur 8000) : auth JWT/RBAC, CRUD services, collecteur periodique, moteur d'alertes (`app/services/alerts.py`, `app/services/anomaly.py`), audit (`app/services/audit.py`).
- **Persistance** : SQLite (`monitoring.db`), SQLAlchemy 2.x. Tables : `users`, `services`, `metrics`, `health_checks`, `alerts`, `audit_logs`.
- **Interface** : Streamlit (`ui/streamlit_app.py`, port 8502) connectee via JWT.

## 3. Composant intelligent

Detection d'anomalies (`app/services/anomaly.py`) :

1. **Z-score glissant** sur les `BASELINE_WINDOW=60` dernieres mesures (`MIN_BASELINE=5`), seuils `Z_SCORE_WARN=3.0`, `Z_SCORE_HIGH=5.0`.
2. **Deviation relative** si `std == 0` (`REL_DEV_WARN=0.5`, `REL_DEV_HIGH=1.0`).
3. **Isolation Forest** (`contamination=0.05`, `n_estimators=100`, `random_state=42`) a partir de 30 mesures.

Chaque alerte `type="anomaly"` porte dans `message` une explication lisible (baseline, ecart-type, z-score/score). Deduplication et auto-cloture par `(service_id, metric_name, type)`.

## 4. Securite et qualite

- JWT Bearer (`/api/v1/auth/login`, `/me`), roles `admin` / `viewer`.
- Mots de passe hashes (bcrypt), secrets dans `.env` (ignore par Git), `.env.example` fourni.
- Journalisation des actions sensibles (`audit_logs`, endpoint admin).
- Validation Pydantic, erreurs HTTP explicites (400/401/403/404/409).
- Tests automatises : `pytest -q` -> 70 passed (etapes 1 a 7).

## 5. Evaluation du detecteur d'anomalies

- **Cold start** : aucune alerte avant `MIN_BASELINE=5` mesures (prevention des faux positifs).
- **Faux positifs** : 0 alerte anomaly declenchee sur les sequences saines des tests (`test_evaluate_service_anomalies_creates_alert`, `test_anomaly_alert_auto_closes_when_back_to_normal`).
- **Detection** : sur 10 points de baseline a 1.0 puis une valeur a 10.0, route 1b (baseline constante) declenche immediatement en `high` (deviation +900%).
- **Temps de calcul** : z-score en O(N) (~microsecondes sur 60 points) ; Isolation Forest ~quelques millisecondes sur 30-60 points (entrainement a la volee, random_state fixe).
- **Limites** : un score d'anomalie n'est pas une certitude ; les seuils sont fixes empiriquement et a recalibrer en production ; la baseline doit etre representative (changement legitime de charge -> faux positifs possibles).

## 6. Limites et extensions

- Pas de detection de derive (drift) sur distribution complete.
- Seuils statiques (pas d'auto-calibrage).
- Persistance SQLite (montee en charge -> PostgreSQL recommande).
- Extensions : detection de doublons, prevision de saturation, notifications externes (Slack/email).
