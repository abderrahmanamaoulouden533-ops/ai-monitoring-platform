# Scenario de demonstration (5 a 7 minutes)

## Preparation (avant la soutenance)

Lancer les 4 processus :

    scripts\start_all.ps1

Verifier :
- Service A : http://localhost:8101/docs
- Service B : http://localhost:8102/docs
- API : http://localhost:8000/docs
- Streamlit : http://localhost:8502

Si necessaire, initialiser la base et les comptes :

    python scripts\seed.py

## Deroulement minute

### 1. Authentification et roles (1 min)
- Ouvrir http://localhost:8502.
- Se connecter en `viewer` / `viewer-change-me` : dashboard en lecture seule.
- Se deconnecter, se connecter en `admin` / `admin-change-me`.
- Montrer via Swagger (`http://localhost:8000/docs`) qu'un `POST /api/v1/services` avec le token
  `viewer` renvoie `403`, et sans token renvoie `401`.

### 2. Tableau de bord multi-services (1 min)
- Montrer `Services = 2`, `Sains = 2`, `Etat global : healthy`.
- Selectionner `service_a`, puis `service_b` : graphiques de latence et compteurs.
- Montrer qu'aucune alerte n'est ouverte.

### 3. Panne injectee et auto-resolution (1.5 min)
Dans un terminal :

    scripts\inject_fault.ps1 -Service a -Action down

- Attendre ~15 s (un cycle de collecte), cliquer sur `Rafraichir`.
- Montrer l'alerte critique `availability` ouverte et `Etat global : degraded`.

Retablir :

    scripts\inject_fault.ps1 -Service a -Action reset

- Attendre ~15 s, rafraichir : l'alerte est passee en `closed`, `resolved_by = system`.

### 4. Latence et alertes multi-seuils (1 min)

    scripts\inject_fault.ps1 -Service a -Action latency -Value 50

- Attendre ~15 s : alertes `latency_avg_ms` (warning) et `latency_p95_ms` (high).
- Reset + remise a zero des compteurs du service A pour faire retomber la moyenne :

    scripts\inject_fault.ps1 -Service a -Action reset
    scripts\inject_fault.ps1 -Service a -Action metrics-reset

- Attendre ~15 s : auto-cloture des alertes de latence.

### 5. Cycle de vie et audit (1 min)
- Dans Streamlit, changer le filtre de statut des alertes (`closed` / `all`).
- Montrer les actions contextuelles (Rouvrir, etc.).
- Appeler `GET /api/v1/audit-logs` en admin et montrer les entrees `auth.login`,
  `alert.auto_close`, `service.update`.

### 6. Qualite et securite (1 min)
- Appeler une route inexistante : JSON `{"detail":"Not Found","code":"NOT_FOUND"}`.
- Envoyer un corps invalide a `/api/v1/auth/login` : `422` avec `code = "VALIDATION_ERROR"`.
- Montrer l'en-tete `X-Process-Time-Ms` dans une reponse Swagger ou via `curl -i`.
- Mentionner le test de rate limiting (429 + `Retry-After`, verifie par pytest et en manuel).

## Conclusion
- Mentionner la suite `pytest` : 77 tests verts.
- Rappeler les limites : polling, SQLite, rate limiting en memoire, modeles de demonstration.
