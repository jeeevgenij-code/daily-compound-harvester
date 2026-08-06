# feature: add auth, password reset, Alembic, Docker & i18n

This PR includes the following changes:

- Add JWT authentication with jti and token revocation
- Add logout and change-password endpoints
- Implement password reset flow with email sending via SMTP (background task)
- Add Alembic for DB migrations and initial migration (users, site_config, revoked_tokens, password_resets)
- Add Dockerfile and docker-compose.yml for containerized deployment with Postgres
- Add i18n endpoint and example translation files
- Add frontend pages: install, login, password reset request/confirm, index
- Add `.env.example` with required environment variables

Notes:
- In development, if SMTP is not configured, reset tokens are printed to the application log for testing. Remove this behavior in production.
- SECRET_KEY must be set in production. Do not commit real secrets.

Checklist:
- [x] Backend: auth, password reset, token revocation
- [x] Alembic migrations
- [x] Docker & docker-compose
- [x] Frontend: install/login/reset pages
- [x] i18n examples

