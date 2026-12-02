"""Load clearly-labelled SYNTHETIC demo data (fictional drugs) so the apps can be tried end to end.
NEVER run in production. The data is marked is_synthetic_test_data and appears as TEST DATA in the UI and in reports."""
import sys
from app.core.config import get_settings
from app.database.session import SessionLocal
from app.services.importer import import_medications, import_interactions

if get_settings().is_prod:
    sys.exit("Refusing to load synthetic data in production")
SRC = {"name": "SYNTHETIC DEMO DATA (fictional drugs, not real medicine)", "version": "demo-1", "license": "demo only",
       "last_updated": "2026-01-01", "is_synthetic_test_data": True}
MEDS = [
    {"name": "Alphaprofen", "strength": "200 mg", "dosage_form": "tablet", "manufacturer": "Democo", "barcode": "6221000000011", "brands": ["Alphafen"], "active_ingredients": ["alphaprofen"], "inactive_ingredients": ["lactose", "starch"]},
    {"name": "Alphaprofen", "strength": "400 mg", "dosage_form": "tablet", "manufacturer": "Democo", "barcode": "6221000000028", "brands": ["Alphafen"], "active_ingredients": ["alphaprofen"], "inactive_ingredients": ["lactose", "starch"]},
    {"name": "Betazole", "strength": "10 mg", "dosage_form": "capsule", "manufacturer": "Democo", "active_ingredients": ["betazole"]},
    {"name": "Gammacillin", "strength": "500 mg", "dosage_form": "capsule", "manufacturer": "Democo", "active_ingredients": ["gammacillin"], "inactive_ingredients": ["gelatin"]},
]
INTER = [{"ingredients": ["alphaprofen", "betazole"], "description": "Synthetic demo interaction (fictional).", "severity": "major (demo)",
          "consequences": "Fictional.", "recommended_action": "Ask a pharmacist.", "source_reference": "demo-fixture"}]
with SessionLocal() as db:
    print(import_medications(db, SRC, MEDS))
    print(import_interactions(db, SRC, INTER))
