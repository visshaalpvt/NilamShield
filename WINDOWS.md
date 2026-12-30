# Windows check (not yet run on Windows)
## Install (PowerShell, in the unzipped folder)
1. 64-bit Python 3.12.
2. Tesseract OCR (with English) and Poppler; add the folders holding tesseract.exe and pdftoppm.exe to PATH.
3. `py -3.12 -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements-dev.txt`
4. `.venv\Scripts\python -m playwright install chromium`

(Using the venv's python.exe directly avoids PowerShell script-policy problems.)

## One script (does steps 3 and 4 and the tests)
`powershell -ExecutionPolicy Bypass -File .\verify.ps1`

Expected: 11 PASS lines; Planted 23, TP 23, no FN or FP; probes 1/2. Anything else is a failure to report.

## Automated
`.venv\Scripts\python verify.py`, then send back VERIFY_RESULTS.txt.

## By hand, synthetic data only
    $env:NILAM_VOICE="fake"; .venv\Scripts\python demo_env.py --reset
Open http://127.0.0.1:8001 in Chrome or Edge as coordinator.
| Check | Expected |
|---|---|
| Register farmer, record consent, create a case by typing (survey 301) | Saved |
| Farmer ID, "Fill by voice", "No, type instead" | Browser never asks for the microphone |
| Agree, speak, stop | Microphone prompt and indicator, then the same sample sentence whatever you say |
| Save without ticking the box (choose Holder type first) | Refused |
| Change survey 125 to 126, tick, save | "Show case" has original 125, corrected 126, a history row |
| Block the microphone in browser settings and try | An error; typing still works |
| Language Tamil, then Hindi | Voice panel is readable |
| As reviewer: Cases, open the case | Voice and hand-entered sources are labelled |

Then stop the server, run `Remove-Item Env:NILAM_VOICE`, start again: no voice button, typing works.

The fake recogniser does not check that audio has sound, so also confirm the Windows microphone indicator appears.

## Consent limitation: no real farmer data
Voice consent is the coordinator's own attestation. It is not independent proof that the farmer consented. The audit log holds only the farmer ID, coordinator and time. It does not record the case or the wording shown, and there is no separate voice-consent withdrawal. Before real use, record who consented, which case, the exact notice and language, when, and withdrawal. That needs an approved schema addition and legal advice.
