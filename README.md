# MedSafe Access

Accessibility-first medication assistant. Arabic (RTL) first with an English toggle, light and dark glass UI. Parts: a static website (`site/`), a FastAPI backend (`backend/`), a pharmacy-counter screen, an admin dashboard (`dashboard/`) and an early Flutter app (`mobile/`).

**Not a medical device.** It never diagnoses, prescribes or says a medicine is "safe". When data is missing it says "not verified" (لم يتم التحقق). Results are suggestions to confirm with a pharmacist or doctor.

## Synthetic data
All demo accounts, medicines and interactions in tests and seed scripts are **SYNTHETIC/TEST**. No real patient data is in this repo. The medicine list used by the live demo is **not included** (see Data).

## Status (honest)
| Part | State |
|---|---|
| Backend API, auth, roles, branches, counter sessions, reminders, reports, OCR matching | Built. 82 automated tests pass (SQLite) |
| Website (`site/`) | Built. Checked in desktop Chrome, light and dark. **Not tested on real phones or Safari** |
| Photo/OCR check | English text and numbers work. **Arabic OCR is weak** (Tesseract); Arabic-only packs are not read. Camera capture untested on real devices |
| Name matching of OCR text | Suggestions with a confidence score. On a small synthetic benchmark (8 images) top-1 was 6/8. Low confidence asks the user to type the name |
| Sign-language / camera recognition | Not built or not tested |
| Docker / Postgres | Written, **untested** |
| Counter, dashboard, Flutter | Older parts; Flutter never run on a device |
| Medicine/interaction data | Origin not verified. Interaction wording is not clinically reviewed |
| Legal (Egypt health-data rules) | Needs legal review |

## Run locally
```
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
sudo apt-get install tesseract-ocr        # optional, for OCR; add tesseract-ocr-ara for Arabic
cp ../.env.example .env                   # set JWT_SECRET (openssl rand -hex 48)
alembic upgrade head                      # creates the schema (SQLite by default)
python -m scripts.create_admin you@example.com   # admin account (prompts / ADMIN_PASSWORD env)
python -m scripts.seed_demo               # optional, SYNTHETIC data only, refuses in production
uvicorn app.main:app --port 8000
python -m pytest -q                       # tests
```
Open http://localhost:8000/ (website) and http://localhost:8000/counter.html (counter screen).

## Database
- Schema = Alembic migrations in `backend/migrations/versions` (`0001` initial, `0002` condition rules, `0003` `communication_sessions.branch_id`). `alembic upgrade head` rebuilds it from nothing; `0003` is safe on a DB that already has the column. Checked: fresh upgrade, downgrade to 0002, upgrade again, and upgrade of a copy of the live demo DB.
- SQLite is the tested engine. Set `DATABASE_URL=postgresql+psycopg://...` for Postgres (untested).
- Models: `backend/app/models`. ERD: `docs/database/ERD.md`.

## Data (restricted)
The medicine CSV used in the demo was supplied for **academic use only** and its origin is unverified, so it is **not in this repo** (`*.csv` is git-ignored). To load your own licensed list:
```
python -m scripts.import_eda_csv medicines.csv --source-name "..." --license "..." --col name=<col> --col active_ingredients=<col>
python -m scripts.seed_condition_rules    # cited condition -> ingredient statements (not clinically reviewed)
```
See `docs/medical-safety/DATA_SOURCES.md`.

## Deploy
- Static site: any static host; proxy `/api` to the backend (the demo uses Vercel plus a tunnel to a sandbox backend, which is fragile).
- Backend: `backend/Dockerfile` (untested) or `uvicorn` behind HTTPS. Set `APP_ENV=production`, a real `JWT_SECRET`, `CORS_ORIGINS`. Use a persistent database. More in `docs/DEPLOYMENT.md`.

## Roles and sessions
patient, pharmacy owner, pharmacist (receptionist is a legacy role). Each area (patient / staff / owner) keeps its own login in the browser, so using two roles in one browser does not log you out.

## Credits and licences
- Photos: Wikimedia Commons, CC0 or public domain (pharmacy shelves, blister pack, Phenergan tablets, hospital pharmacy). Details in `site/credits.html`. Background pattern and logo were made for this project.
- OCR: Tesseract (Apache-2.0) via pytesseract. Fonts: DejaVu (free licence).
- Python/JS libraries keep their own licences.

## CI
`.github/workflows/ci.yml` runs the backend tests, checks that migrations apply to an empty database, and builds the counter/dashboard. The frontend jobs have not run on GitHub yet.
