"""Import a medicine catalog CSV (e.g. the Egyptian Drug Authority file) into the verified catalog.

The EDA file's column names are not known to this project, so you map them explicitly:
  python -m scripts.import_eda_csv medicines.csv --source-name "EDA medicine list" --source-url https://... \
      --license "<license/terms>" --version 2026-11 --last-updated 2026-11-01 \
      --col name=trade_name --col strength=strength --col dosage_form=form --col manufacturer=company \
      --col active_ingredients=active --col barcode=barcode

active_ingredients cells are split on ';' or '+' or ','. Inactive ingredients are left as 'Information unavailable'
unless you map --col inactive_ingredients=<column>. Nothing is inferred or invented.
"""
import argparse, csv, re
from app.database.session import SessionLocal
from app.services.importer import import_medications

ap = argparse.ArgumentParser()
ap.add_argument("csv"); ap.add_argument("--source-name", required=True); ap.add_argument("--source-url")
ap.add_argument("--license"); ap.add_argument("--version"); ap.add_argument("--last-updated")
ap.add_argument("--col", action="append", default=[], help="field=csv_column")
ap.add_argument("--encoding", default="utf-8-sig"); ap.add_argument("--batch", type=int, default=1000)
a = ap.parse_args()
m = dict(c.split("=", 1) for c in a.col)
if "name" not in m:
    ap.error("--col name=<column> is required")
meta = {"name": a.source_name, "url": a.source_url, "license": a.license, "version": a.version, "last_updated": a.last_updated}
split = lambda s: [x.strip() for x in re.split(r"[;+,]", s or "") if x.strip()]
rows, total = [], 0
def flush():
    global rows, total
    if rows:
        with SessionLocal() as db:
            r = import_medications(db, meta, rows)
        total += len(rows); print("batch", r); rows = []
with open(a.csv, newline="", encoding=a.encoding) as f:
    for r in csv.DictReader(f):
        g = lambda k: (r.get(m[k]) or "").strip() or None if k in m else None
        row = {"name": g("name"), "name_ar": g("name_ar"), "strength": g("strength"), "dosage_form": g("dosage_form"),
               "manufacturer": g("manufacturer"), "barcode": g("barcode"), "registration_number": g("registration_number"),
               "active_ingredients": split(g("active_ingredients")) if "active_ingredients" in m else []}
        if "inactive_ingredients" in m:
            row["inactive_ingredients"] = split(g("inactive_ingredients"))
        rows.append(row)
        if len(rows) >= a.batch:
            flush()
flush()
print("rows imported:", total)
