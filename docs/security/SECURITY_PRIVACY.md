# Security and privacy
Implemented: Argon2id hashing, short-lived JWT with refresh rotation, lockout, rate limits, security headers, upload size/type checks, role-based authorization with patient ownership tests, audit log, report sharing needs consent and expires (72h default).
Not done: external pen test, encrypted-at-rest fields (use disk/DB encryption), real email delivery for verify/reset (dev tokens only), MFA.
Legal: Egyptian Personal Data Protection Law 151/2020 applies to health data (sensitive). This needs legal review: consent text, data residency, DPO, breach process. Nothing here is legal advice.
