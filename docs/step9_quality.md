# Etape 9 - Qualite, securite et performance

## Limitation de requetes

- Middleware en memoire `app/core/rate_limit.py`.
- Cle : `(client IP, methode HTTP, chemin)`.
- Defaut : `RATE_LIMIT_REQUESTS_PER_MINUTE=120` sur une fenetre de `60 s`.
- Depassement : HTTP `429` avec JSON `{"detail": "Rate limit exceeded", "code": "RATE_LIMITED"}` et en-tete `Retry-After`.
- `/health` et la documentation ne sont pas limites.
- Limite : etat en memoire, non distribue. En production multi-processus, utiliser Redis ou un stockage partage.

## Gestion d'erreurs structuree

Toutes les erreurs renvoient un JSON avec au minimum `detail` et `code` :

- `422` : `{"detail": [...], "code": "VALIDATION_ERROR", "message": "Validation error"}`
- `401` : `{"detail": "...", "code": "UNAUTHORIZED"}`
- `403` : `{"detail": "...", "code": "FORBIDDEN"}`
- `404` : `{"detail": "Not Found", "code": "NOT_FOUND"}`
- `409` : `{"detail": "...", "code": "CONFLICT"}`
- `429` : `{"detail": "Rate limit exceeded", "code": "RATE_LIMITED"}`
- `500` : `{"detail": "Internal server error", "code": "INTERNAL_ERROR"}`

Les erreurs `500` sont journalisees avec la pile d'exception ; aucun detail interne n'est expose au client.

## Temps de reponse

- Chaque reponse porte `X-Process-Time-Ms`.
- Les requetes depassant `SLOW_REQUEST_THRESHOLD_MS` (500 ms par defaut) sont journalisees en `WARNING`.
- Script de mesure : `python scripts\benchmark.py` (API demarree, compte admin seede).

## Tests

`tests/test_step9_quality.py` couvre :

- declenchement du `429` et presence de `Retry-After` ;
- desactivation du rate limiting ;
- presence de `X-Process-Time-Ms` ;
- temps de reponse de `/health` sous 2 s ;
- erreurs structurees `404`, `422`, `500`.

## Limites

- Le benchmark est manuel et ne remplace pas un outil de charge type Locust.
- Le rate limiting n'est pas distribue.
- La mesure de temps est applicative (middleware), pas un tracing distribue.
