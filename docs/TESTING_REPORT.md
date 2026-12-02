# Testing Report

## Automated Phase 8 results
The Phase 8 report records 39 executed checks: 39 passed and 0 failed. It includes Flask test-client checks, Docker routes, SQLite, password hashing, model loading and an isolated donation workflow.

## Manual status
Desktop/mobile appearance, browser upload dialogs and complete visual interaction remain `Not Tested` until captured and confirmed manually. This is not counted as an automated pass.

## Verification limits
- Several checks verified HTTP behavior rather than the complete browser UX.
- Login, signup, photo, profile, prediction, donation and deletion behavior was exercised with disposable data.
- Mobile and visual appearance remain manual.
- No real account deletion or password change was made on the original database.

## CI issues
1. **Concurrent SQLite initialization:** two Gunicorn workers started before migrations completed and one received duplicate-column errors. Startup now uses `BEGIN IMMEDIATE`.
2. **Fresh-clone database mount:** a missing file mount could create `food_waste.db` as a directory. Compose now mounts `./data/` and `get_db()` creates the database parent directory.

## Reproducible test
Run:
```powershell
.\venv\Scripts\python.exe test_phase8.py
```

## Security limitations
Tests verify sessions, password hashes and upload signatures. They do not test browser CSRF, production hosting, penetration resistance or real-user consent.
