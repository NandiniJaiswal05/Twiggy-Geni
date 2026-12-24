# Server settings

| Environment name | Reader | Default | Change impact |
|---|---|---|---|
| TWIGGY_DB | twiggy/config.py → store.py | Project root `twiggy.db`, `/data/twiggy.db` in Docker | File must be writable. Back up before changing paths. |
| STEP_SECONDS | twiggy/config.py → commerce.py | 20 | Positive integer. Changes projected status of existing orders. |
| PUBLIC_ORIGIN | twiggy/config.py → api.py | HTTP request host locally | Single origin without path. HTTPS required on Cloud Run. |
| TWIGGY_HTTP_LOGS | twiggy/config.py → telemetry.py | 0 | 1 enables anonymous JSON duration, completion, route, request ID and status records. |
| TWIGGY_EPHEMERAL_DEMO | twiggy/config.py | 0 | Disposable environments only. Cannot be combined with Firestore. |
| TWIGGY_FIRESTORE_PROJECT | twiggy/config.py | Unset | Explicit Cloud Run project with attached service identity. Leave unset locally. |
| TWIGGY_FIRESTORE_DATABASE | twiggy/config.py | Unset | Must be `twiggy-genie` with a project. No fallback to the default database. |
| K_SERVICE | twiggy/config.py | Absent locally | Set by the Cloud Run platform. Triggers preview safeguards. |
| PORT | Dockerfile | 8080 | Must match hosting routing |

Set values in the process environment before startup. The app does not load `.env` automatically. See [the example](../.env.example). No Google Cloud account, key or billing ID belongs here. Session bearers last seven days unless revoked; sign out to invalidate a session. Invite and group codes expire after an hour. Use fictional addresses for demos. The local database and backups contain personal state; do not include them in logs or source bundles.
