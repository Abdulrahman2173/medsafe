# Deployment
- Run API behind TLS (reverse proxy). `APP_ENV=production` enforces a real JWT secret, disables seeding, and tightens CORS.
- `docker compose up --build` (UNTESTED). Run `docker compose config` first.
- Postgres: managed instance, automated backups, `scripts/backup.sh` / `restore.sh` as a baseline. Test a restore.
- Serve counter/src and dashboard/dist as static files; set counter `config.js` API URL.
- Set `CORS_ORIGINS` explicitly. Rotate JWT secret on compromise (invalidates sessions).
- Monitoring: `/health` endpoint, structured logs, alert on 5xx and failed logins. Add Sentry or similar.
- Before any real patient: legal review, penetration test, clinical review of safety wording, real licensed data.
