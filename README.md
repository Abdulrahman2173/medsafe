# MedSafe Access

A medication helper for people who find pharmacies and medicine boxes hard to deal with: patients who read Arabic more easily than English, older people, people with low vision, and people who cannot speak or hear well. It runs as a website in Arabic (right to left) with an English toggle, light and dark mode, big buttons and very little text.

**It is not a medical device.** It never diagnoses, never prescribes and never says a medicine is "safe". When something is unknown it says so ("not verified", لم يتم التحقق). Every result is a suggestion to confirm with a pharmacist or doctor.

> All accounts, patients and medicines in tests, seed scripts and screenshots are **SYNTHETIC / TEST**. No real patient data is in this repository.

## Live demo

https://medsafe-access.vercel.app

The live demo runs on synthetic (made-up) data only. MedSafe Access is a student academic project, not a medical product, and nothing on the site is medical advice.

## What it does

**For patients**
- Register, record conditions, current medicines, allergies and an emergency contact.
- Look up a medicine by name, by photo of the box (OCR), or by barcode.
- Get a check against the patient's allergies, conditions and other medicines. Each alert says what matched and where the information came from.
- Keep a medicine list, reminders, and a report to show a doctor.

**At the pharmacy counter**
- A counter screen with 15 fixed picture buttons (headache, fever, emergency and so on) so a patient can say what they need without speaking. The pharmacist sees the request in words on a desk screen and answers with ready reply templates.
- Pharmacies can have several branches; each counter screen and each pharmacist belongs to a branch.

**For pharmacy owners and admins**
- Owners manage branches, pharmacists, counter devices and see aggregate numbers only (no patient choices unless the patient consented).
- Admins manage data sources and see the audit log.

## How it works

```
browser (site/)  --->  /api/v1  (FastAPI, backend/)  --->  SQL database (SQLite tested, Postgres untested)
   static HTML/JS         auth, patients, medicines,           medicines, ingredients, rules,
   Arabic + English       safety checks, OCR, counter,         patients, sessions, audit log
                          reports, owner/admin
```

**Safety checks are rules, not AI.** The code in `backend/app/safety` compares ingredient names from the database:
1. Allergies: the patient's recorded allergen against the medicine's active ingredients, its name, and same-family ingredients (possible cross reaction).
2. Conditions: rows of `condition_ingredient_rules`, each with a source page, say "this source lists this ingredient as a caution for this condition".
3. Interactions: only records loaded from a cited data source.
Levels are `no_known_match`, `review_required`, `high`, `critical`. `no_known_match` is shown with the text that it does not mean the medicine is safe. If the medicine has no ingredient data, or the patient entered free text we cannot map, the result says the check was incomplete instead of staying silent.

**Photo of a box (OCR).** `backend/app/ai/ocr.py` cleans the photo with OpenCV (evens out light, tries rotations and both polarities) and reads it with Tesseract (English, and Arabic when installed). `backend/app/ai/matching.py` then compares the text to the medicine catalog with fuzzy name matching, normalized Arabic spelling, and a score. It returns ranked suggestions. If confidence is low it asks the user to type the name or scan the barcode, and it never picks for the user: the patient must confirm.

**Experimental: Gemini scan reader.** If a Gemini API key is set (`GEMINI_API_KEY`), a box photo can also be read by Google's Gemini model instead of Tesseract, and an optional "AI second look" can add a short comment on a check result. This is experimental: the AI output is an unverified suggestion and can be wrong, the same rules (never diagnose, never prescribe, never say "safe") still apply, and the app works fully without it. Note that Gemini's free tier may use submitted data for training, so do not send real patient photos or data through it.

**Accounts and areas.** Roles: patient, pharmacy owner, pharmacist (receptionist is an old role kept for existing accounts), admin. The browser keeps a separate login per area (patient, staff, owner), so testing two roles in one browser does not log you out.

**Privacy.** Health data needs the patient's consent at registration, access is logged, passwords are hashed with Argon2, and reports are shared by short-lived links.

## Repository layout
| Path | What |
|---|---|
| `site/` | the website (HTML, CSS with a glass look, JS) |
| `backend/app` | API, models, safety rules, OCR and matching |
| `backend/migrations` | Alembic schema migrations (`0001` to `0003`) |
| `backend/tests` | 82 automated tests |
| `backend/scripts` | create admin, seed demo data, import a medicine CSV, seed condition rules |
| `counter/`, `dashboard/`, `mobile/` | older counter app, admin dashboard (React) and Flutter app |
| `docs/` | architecture, database ERD, security, data sources, deployment |

## Run it yourself
```
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
sudo apt-get install tesseract-ocr          # for OCR; add tesseract-ocr-ara for Arabic
cp ../.env.example .env                     # set JWT_SECRET: openssl rand -hex 48
alembic upgrade head                        # creates the database
python -m scripts.create_admin you@example.com
python -m scripts.seed_demo                 # optional, SYNTHETIC data, refuses in production
uvicorn app.main:app --port 8000
python -m pytest -q                         # run the tests
```
Open http://localhost:8000/ for the website and http://localhost:8000/counter.html for the counter screen.

## Database
- Schema comes only from Alembic migrations. `alembic upgrade head` builds it from nothing. `0003` adds `communication_sessions.branch_id` and is safe to run on a database that already has it.
- Checked: fresh upgrade, downgrade to `0002`, upgrade again, and upgrade of a copy of the demo database.
- SQLite is what is tested. For Postgres set `DATABASE_URL=postgresql+psycopg://...` (not tested).

## Data (restricted)
The medicine list used in the demo was supplied for academic use only and its origin is not verified, so it is **not in this repository** (`*.csv` is git-ignored). To load your own licensed list:
```
python -m scripts.import_eda_csv medicines.csv --source-name "..." --license "..." --col name=<column> --col active_ingredients=<column>
python -m scripts.seed_condition_rules      # cited condition to ingredient statements, not clinically reviewed
```
See `docs/medical-safety/DATA_SOURCES.md`.

## Deploy
The static site can go on any static host and must proxy `/api` to the backend. The backend runs with `uvicorn` behind HTTPS, or with `backend/Dockerfile` (untested). Set `APP_ENV=production`, a real `JWT_SECRET`, `CORS_ORIGINS`, and keep the database on a disk that survives restarts. See `docs/DEPLOYMENT.md`. The CI workflow runs the tests and checks the migrations on an empty database.

## Honest limits
- Arabic OCR is weak (Tesseract). English text and numbers work better. Boxes with only Arabic text are often not read, and then the app asks the user to type the name.
- On a small synthetic benchmark (8 images) the first suggestion was right 6 of 8 times. This is not a measure of real accuracy; it was not tested on real boxes.
- Camera capture on real phones, Safari, and sign-language recognition are not tested or not built.
- Docker, Postgres and the Flutter app are untested.
- The medicine data origin is unverified, and condition and interaction wording is not clinically reviewed. Egyptian health-data law compliance needs a legal review.

## Credits
- Photos: Wikimedia Commons, CC0 or public domain (pharmacy shelves, blister pack, Phenergan tablets, hospital pharmacy). Details in `site/credits.html`. Logo and background pattern were made for this project.
- OCR: Tesseract (Apache-2.0) through pytesseract. Fonts: DejaVu.
- Other libraries keep their own licences.
