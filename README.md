# NilamShield core (Python 3, no installs)
- App: `python nilam.py`, then open http://127.0.0.1:8000
- Tests: `python test_nilam.py`
- Score: `python nilam.py eval && python score.py data/ground_truth.csv findings.csv gaps.csv`
- Page images: put the dataset's `documents/` folder in `data/`.

Limits: local single user with no login (reviewer name is typed); reads pre-extracted CSVs, no OCR or AI; no case entry, uploads, corrections, reports or Zoho adapter yet.
Synthetic results are not real-world accuracy. Survey leading-zero handling was added after seeing a false flag in the score.

## Intake and evidence
Open http://127.0.0.1:8000/intake. Test with `python test_intake.py`. Data is in `nilam.db` and originals in `store/`; back up both.

## Sign-in (replaces the earlier no-login note)
1. `pip install -r requirements.txt`
2. `python nilam.py create-admin`, then `python nilam.py`. Create users and assign cases at /admin.
Coordinator: own or assigned cases. Reviewer: reads all, decides. FPO Manager: reads all, registers farmers, assigns. Admin: users, assignment, configuration; no case data.
New tables (additive): user, session, assignment, farmer_owner. Existing tables are unchanged. These roles are not checked against schema v1.0.
Not production ready: no TLS (cookie lacks Secure), no security review, no password change or MFA, database and files unencrypted, lockout can be abused to block a user.

## OCR (Phase 1)
Needs the `tesseract` (eng) and `pdftoppm` programs. Extract on /intake, find suggestion IDs with "Show case", then accept or reject.
Browser test: `pip install playwright pillow`, `playwright install chromium`, `python test_browser.py`.

## OCR benchmark
`python bench.py` (20 land/assessment records). Latest output is in BENCH.txt. Pages are generated with the labels the parser expects, so this is a regression check, not accuracy on real documents. If every sampled page image exists in data/documents, those are used instead.
Known gaps: heavy speckle noise, handwriting, Tamil.

## Evidence Replay for OCR values
On /intake, enter a case ID and choose "Check OCR values". Flags set review order; they are not probabilities.

Setup and checks on Windows: see WINDOWS.md. Run `python verify.py` for all tests and scoring.
Voice intake is a test-mode prototype (NILAM_VOICE=fake); see the consent limitation in WINDOWS.md.
