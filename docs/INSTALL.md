# Installation
Requirements: Python 3.12, Node 20, tesseract-ocr (+ `tesseract-ocr-ara` for Arabic), fonts-dejavu, Chrome (for e2e only), PostgreSQL 16 for production, Flutter 3.x for the mobile app.
1. Copy `.env.example` to `.env`; set `JWT_SECRET` and `DATABASE_URL`.
2. `cd backend && pip install -r requirements.txt "psycopg[binary]" && alembic upgrade head`.
3. Create an admin: `python scripts/create_admin.py`.
4. Load real data (see docs/medical-safety/DATA_SOURCES.md): `python scripts/import_eda_csv.py --help` takes an explicit column mapping.
5. Demo only: `python scripts/seed_demo.py` (SYNTHETIC; refuses when APP_ENV=production).
6. Mobile: `cd mobile && flutter create . && flutter pub get && flutter run` (untested).
Known: the Alembic migration was generated and run on SQLite only. Run it on a scratch Postgres and review before production.
