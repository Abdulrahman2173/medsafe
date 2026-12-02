#!/usr/bin/env bash
# Local end-to-end run: API (SQLite) + counter + dashboard + headless Chrome (needs: playwright, google-chrome, node).
# Uses SYNTHETIC demo data only. Usage: bash scripts/run_e2e.sh
set -euo pipefail
cd "$(dirname "$0")/../backend"
rm -f e2e.db
export DATABASE_URL=sqlite:///./e2e.db APP_ENV=development RATE_LIMIT_ENABLED=false
E2E_ADMIN_PW="Aa1-$(python3 -c 'import secrets;print(secrets.token_hex(8))')"; E2E_OWNER_PW="Bb2-$(python3 -c 'import secrets;print(secrets.token_hex(8))')"; E2E_PHARM_PW="Cc3-$(python3 -c 'import secrets;print(secrets.token_hex(8))')"
export JWT_SECRET=$(python3 -c "import secrets;print(secrets.token_urlsafe(48))")
export CORS_ORIGINS="http://localhost:8099,http://localhost:5173"
python3 -m alembic upgrade head >/dev/null
ADMIN_PASSWORD=''"$E2E_ADMIN_PW"'' python3 -m scripts.create_admin admin@example.com >/dev/null
python3 -m scripts.seed_demo >/dev/null
python3 -m uvicorn app.main:app --port 8000 > /tmp/api.log 2>&1 & API=$!
(cd ../counter/src && python3 -m http.server 8099 >/tmp/c.log 2>&1) & CNT=$!
(cd ../dashboard && npx vite --port 5173 --strictPort >/tmp/d.log 2>&1) & DSH=$!
trap 'kill $API $CNT $DSH 2>/dev/null || true; pkill -f "vite --port 5173" || true' EXIT
sleep 7
A=http://localhost:8000/api/v1; J='content-type: application/json'
tok() { python3 -c "import sys,json;print(json.load(sys.stdin)['$1'])"; }
curl -s -X POST $A/auth/register -H "$J" -d '{"full_name":"Owner Demo","email":"owner@example.com","password":"'"$E2E_OWNER_PW"'","date_of_birth":"1985-01-01","health_data_consent":true}' >/dev/null
AT=$(curl -s -X POST $A/auth/login -H "$J" -d '{"email":"admin@example.com","password":"'"$E2E_ADMIN_PW"'"}' | tok access_token)
PH=$(curl -s -X POST $A/pharmacies -H "authorization: Bearer $AT" -H "$J" -d '{"name":"Demo Pharmacy","owner_email":"owner@example.com","emergency_guidance":"Demo guidance: call the facility emergency number."}' | tok id)
OT=$(curl -s -X POST $A/auth/login -H "$J" -d '{"email":"owner@example.com","password":"'"$E2E_OWNER_PW"'"}' | tok access_token)
DT=$(curl -s -X POST $A/pharmacies/$PH/devices -H "authorization: Bearer $OT" -H "$J" -d '{"label":"Counter 1"}' | tok device_token)
curl -s -X POST $A/pharmacies/$PH/staff -H "authorization: Bearer $OT" -H "$J" -d '{"full_name":"Demo Pharmacist","email":"pharm@example.com","password":"'"$E2E_PHARM_PW"'","role":"pharmacist"}' >/dev/null
export API=$A COUNTER_URL=http://localhost:8099 DASH_URL=http://localhost:5173 DEVICE_TOKEN=$DT ADMIN_EMAIL=admin@example.com ADMIN_PW=''"$E2E_ADMIN_PW"'' STAFF_EMAIL=pharm@example.com STAFF_PW="$E2E_PHARM_PW"
export OUT=${OUT:-../docs/screenshots}
timeout 100 python3 ../scripts/e2e_browser.py
