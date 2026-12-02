import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.ratelimit import RateLimitMiddleware
from app.database.session import SessionLocal
from app.api import auth, patients, medications, safety, reports, reminders, counter, pharmacy, admin, owner
from app.models import CommunicationTemplate
from app.services.counter_buttons import TEMPLATES

logging.basicConfig(level=logging.INFO)


def seed_templates(db):
    for key, ar, en, cat in TEMPLATES:
        if not db.scalar(select(CommunicationTemplate).where(CommunicationTemplate.key == key)):
            db.add(CommunicationTemplate(key=key, text_ar=ar, text_en=en, category=cat))
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()  # fail fast on bad configuration
    try:
        with SessionLocal() as db:
            seed_templates(db)
    except Exception:  # schema not migrated yet
        logging.getLogger("medsafe").warning("Skipped template seeding: run `alembic upgrade head` first")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="MedSafe Access API", version="1.0.0-rc1", lifespan=lifespan,
                  description="Medication Safety & Healthcare Accessibility for Everyone. "
                              "Not a diagnostic or prescribing system.",
                  docs_url="/docs", redoc_url="/redoc", openapi_url="/openapi.json")
    install_error_handlers(app)
    app.add_middleware(RateLimitMiddleware)
    if s.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                           allow_methods=["*"], allow_headers=["*"], allow_credentials=False)

    @app.middleware("http")
    async def sec_headers(request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        # only the demo page may frame the counter and staff pages, and only from the same origin
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN" if request.url.path in ("/counter.html", "/staff.html") else "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Cache-Control", "no-store")
        if s.is_prod:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return resp

    v1 = APIRouter(prefix="/api/v1")
    for r in (auth.router, patients.router, medications.router, safety.router, reports.router, reminders.router,
              counter.router, pharmacy.router, admin.router, owner.router):
        v1.include_router(r)

    @v1.get("/health", tags=["system"])
    def health():
        return {"status": "ok"}

    app.include_router(v1)
    @v1.get("/public/features", tags=["system"])
    def public_features():
        from app.ai import vision
        return {"ai_reader": vision.enabled()}

    @v1.get("/public/stats", tags=["system"])
    def public_stats():
        """Aggregate counts only (no personal data)."""
        from sqlalchemy import func, select
        from app.database.session import SessionLocal
        from app.models.clinical import Medication, ActiveIngredient
        with SessionLocal() as db:
            n = lambda m: db.scalar(select(func.count()).select_from(m)) or 0
            try:
                from app.models.clinical import DrugInteraction as DI
                inter = n(DI)
            except Exception:
                inter = 0
            return {"medications": n(Medication), "active_ingredients": n(ActiveIngredient), "interactions": inter}

    # Serve the website (site/) and the pharmacy counter (counter/src) from the same origin: no CORS, no extra server.
    import os
    from pathlib import Path
    from fastapi.staticfiles import StaticFiles
    root = Path(__file__).resolve().parents[2]
    counter_dir = Path(os.environ.get("COUNTER_DIR") or root / "counter" / "src")
    site_dir = Path(os.environ.get("SITE_DIR") or root / "site")
    if (counter_dir / "index.html").exists():
        app.mount("/counter", StaticFiles(directory=str(counter_dir), html=True), name="counter")
    if (site_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(site_dir), html=True), name="site")
    return app


app = create_app()
