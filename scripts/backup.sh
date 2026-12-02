#!/usr/bin/env bash
# pg_dump backup. Encrypt and store off-host. Untested against a live Postgres.
set -euo pipefail
pg_dump "${DATABASE_URL_PLAIN:?set a libpq URL}" | gzip > "backup-$(date +%F-%H%M).sql.gz"
