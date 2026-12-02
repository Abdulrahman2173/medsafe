# Architecture
```mermaid
flowchart LR
  M[Flutter patient app] --> API
  C[Counter tablet web app] -->|REST + WebSocket| API
  D[React admin dashboard] --> API
  API[FastAPI] --> DB[(PostgreSQL)]
  API --> OCR[Tesseract OCR]
  API --> SAFE[Safety engines: allergy, interaction, duplicates, matching]
  API --> PDF[Bilingual PDF reports]
```
Layers: api (routers) -> services -> safety/ai -> models (SQLAlchemy). Safety engines are deterministic and rule-based on stored, sourced data. An LLM is optional and never decides safety.
## Safety result model
Each check returns findings with a level (match / possible / information unavailable) plus the source name and record. Missing data returns "could not be verified", never "safe".
## ERD
See docs/database/ERD.md (generated from the SQLAlchemy metadata).
## Roadmap
P1 core + safety + counter (done, RC). P2 real data import, Arabic OCR tuning. P3 mobile app build and device testing. P4 pharmacy integrations, audits. P5 compliance, pilot.
## MVP scope and risks
MVP: scan, allergy/interaction check with sources, reports, counter. Risks: data licensing, OCR accuracy on Arabic packaging, legal classification as medical software, patient misuse of results.
