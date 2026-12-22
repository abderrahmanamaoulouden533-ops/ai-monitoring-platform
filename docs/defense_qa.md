# Preparation soutenance — Questions / reponses

## Pitch de 2 minutes

"Nous avons construit une plateforme de monitoring de services IA avec FastAPI, SQLite et Streamlit.
Deux services IA simules exposent sante et metriques. Un collecteur asynchrone les interroge
periodiquement, stocke les echantillons et declenche des alertes par seuils et par detection
d'anomalies. L'API est securisee par JWT avec roles admin/viewer, rate limiting et erreurs
structurees. L'interface Streamlit permet de suivre la sante globale, les metriques par service et
le cycle de vie des alertes. La suite de 77 tests et le benchmark valident le fonctionnement."

## Questions probables

1. **Pourquoi FastAPI plutot que Flask ou Django ?**
   Validation Pydantic native, OpenAPI automatique, support async utile pour le collecteur, plus
   leger que Django pour un prototype.

2. **Comment fonctionne le collecteur ?**
   Tache `asyncio` lancee dans le `lifespan` FastAPI ; toutes les 15 s (configurable), elle interroge
   `/health` et `/metrics` de chaque service actif avec `httpx.AsyncClient` et un timeout court.

3. **Comment evitez-vous les doublons d'alertes ?**
   Une alerte active unique par `(service_id, metric_name)` parmi les statuts actifs
   (`open`, `acknowledged`, `ignored`). Si elle existe, on met a jour la valeur observee.

4. **Comment se fait l'auto-resolution ?**
   A chaque cycle, si la metrique repasse sous le seuil (ou si le service redevient sain), l'alerte
   active est passee a `closed` avec `resolved_by = "system"` et une entree d'audit est creee.

5. **Pourquoi avoir ecarte passlib ?**
   Incompatibilite connue avec `bcrypt >= 4.x`. Nous utilisons directement `bcrypt.hashpw` et
   `bcrypt.checkpw`, ce qui supprime une dependance fragile.

6. **Comment sont appliques les roles ?**
   `get_current_user` decode le JWT et recharge l'utilisateur en base (verifie `is_active`).
   `require_role("admin")` renvoie `403` si le role ne correspond pas. Les lectures utilisent
   `get_current_user`.

7. **Que contient le JWT et que se passe-t-il s'il expire ?**
   `sub`, `role`, `iat`, `exp`, signe HS256 avec `JWT_SECRET_KEY`. Un token expire ou invalide donne
   `401`. Limite : pas de revocation avant expiration.

8. **Comment evaluez-vous la detection d'anomalies ?**
   Nous injectons des anomalies controlees et etiquetees, puis executons les tests dedies
   (`tests/test_step7_anomaly.py`). Les limites (non supervise, fenetre de prechauffage, seuils)
   sont documentees.

9. **Pourquoi les seuils de latence sont-ils a 20 ms et 40 ms ?**
   Les services simules tournent a 1-3 ms ; ces seuils permettent de declencher les alertes lors de
   l'injection de 50 ms de latence pour la demo. Ils sont configurables via `.env`.

10. **Comment fonctionne le rate limiting ?**
    Middleware en memoire par `(IP, methode, chemin)` : 120 req/min par defaut, `429` + `Retry-After`
    au-dela. Limite : non distribue en multi-processus, a remplacer par Redis en production.

11. **Pourquoi conserver `detail` dans les erreurs ?**
    Compatibilite avec les clients et tests existants ; on ajoute `code` pour un traitement
    programmatique sans casser le contrat precedent.

12. **Quelles sont les limites de la base SQLite ?**
    Adaptee a un prototype mono-processus et a faible volume ; pour de la production ou du multi-worker,
    passer a PostgreSQL et externaliser l'etat du rate limiting.

13. **Comment garantissez-vous qu'aucun secret n'est dans Git ?**
    `.env` est dans `.gitignore` ; seul `.env.example` est versionne avec des valeurs factices.
    Les comptes seed sont documentes comme a changer en production.

14. **Quels sont les resultats de performance ?**
    Benchmark sur les endpoints cles : moyennes entre ~3 ms (`/health`) et ~7 ms (`/services`,
    `/alerts`), P95 sous 9 ms, tres en dessous du seuil de requete lente (500 ms).

15. **Quelles evolutions verriez-vous ?**
    Passage a PostgreSQL, rate limiting distribue (Redis), revocation/rafraichissement JWT, collecte
    poussee (OpenTelemetry/Prometheus), modeles IA reels avec suivi de derive.
