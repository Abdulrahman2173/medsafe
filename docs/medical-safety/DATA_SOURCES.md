# Medical safety rules and data sources
Rules: never diagnose or prescribe; never invent ingredients or interactions; missing data is not safety; always show the source; test data is labelled SYNTHETIC; emergencies show the configured emergency guidance.
Data: no real medication or interaction data ships. Options: Egyptian Drug Authority (EDA) catalog CSV (import with explicit column mapping), RxNorm/DailyMed (public, US names), DrugBank or similar (commercial licence). Check each licence before use and store the source name with every record. Interaction coverage for Egyptian trade names requires mapping to active ingredients, which needs clinical review.
Counter pictograms communicate a need only; they never imply a medicine.

## Medicine catalog actually imported (Nov 26, 2026)
File `eg_drugs.csv` supplied by the user (Drive folder "Egyptian Drug Authority data"): 26,562 rows; imported 26,555 medications (7 merged by identical name), 8,612 active ingredients, 59,952 links. Columns used: name, arabic, company, active, barcode. 23,805 rows have an `active` value; 2,757 have none and show "Information unavailable".
Provenance is UNVERIFIED: the file has no EDA header, licence or date, and contains derived columns (uses_summary, warning_* flags, matched_fda_ingredients) that look machine-generated. Those derived columns are NOT imported. Do not present the catalog as official EDA data until the owner confirms its origin and licence.
Import command (about 80 s on SQLite):
python -m scripts.import_eda_csv eg_drugs.csv --source-name "eg_drugs.csv (provenance unverified)" --license "unknown" --version 2026-11-24 --col name=name --col name_ar=arabic --col manufacturer=company --col active_ingredients=active --col barcode=barcode
Interactions: no dataset loaded, so interaction checks return "could not be verified".

## Condition -> ingredient cautions (third table: condition_ingredient_rules)
Source: NHS medicine pages (who can and cannot take): paracetamol, ibuprofen, naproxen, aspirin, diclofenac, pseudoephedrine. Read 2026-11-28; each row stores the page URL. Wording on those pages is "may not be suitable if ..." so results are "review required: ask a pharmacist", never "do not take" and never "safe". Rows are `sourced_not_clinically_reviewed`. Only these 6 ingredients and 8 conditions are covered; everything else is "not checked".
The eg_drugs.csv columns warning_kidney / warning_liver / warning_heart / ... and the summaries are NOT imported: they are derived, unsourced, and inconsistent (for example a paracetamol combination is flagged 0 for liver). Barcodes in the file are placeholders/duplicated for many rows.
