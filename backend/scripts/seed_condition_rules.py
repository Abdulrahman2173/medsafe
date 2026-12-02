"""Load cited condition->ingredient caution rules from app/data/condition_rules.json (idempotent).
Usage: python -m scripts.seed_condition_rules"""
import json
from datetime import date
from pathlib import Path
from sqlalchemy import select
from app.database.session import SessionLocal
from app.models import ConditionIngredientRule

rows = json.loads((Path(__file__).resolve().parents[1] / "app" / "data" / "condition_rules.json").read_text(encoding="utf-8"))
n = 0
with SessionLocal() as db:
    for r in rows:
        if db.scalar(select(ConditionIngredientRule).where(ConditionIngredientRule.condition_key == r["condition_key"],
                     ConditionIngredientRule.ingredient == r["ingredient"], ConditionIngredientRule.source_url == r["source_url"])):
            continue
        db.add(ConditionIngredientRule(**{**r, "retrieved_on": date.fromisoformat(r["retrieved_on"])}))
        n += 1
    db.commit()
print("rules added:", n, "of", len(rows))
