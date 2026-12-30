# Demo (synthetic data, about six steps)
`python test_demo.py` runs this journey automatically and saves `demo/land_record.png` and `demo/case_summary.png`.
1. Coordinator, /intake: register a farmer, record consent, create a case with survey 125, subdivision 4C.
2. Upload demo/land_record.png as a Land record (it reads 152/4C).
3. Run OCR, then "Check OCR values": compare each crop and accept.
4. Reviewer, /dashboard: open the case, "Review findings": rule R01 shows 125 against 152.
5. Record a decision.
6. /dashboard: the case summary, follow-ups, evidence hashes; print to PDF.
Say: the page is generated for the demo, and the results are not OCR accuracy.

## Run a separate demo environment
    pip install -r requirements.txt
    python demo_env.py --reset
It prints new random passwords for `coordinator` and `reviewer`. Open http://127.0.0.1:8001. Data lives in demo_run/ and never touches nilam.db. It starts with the 50 synthetic cases.
Expected: the new case shows R01, 125 and 152, plus missing Assessment record and Photo.

## If OCR fails
On /intake use "Enter a field from a document": the uploaded record's ID, Survey_No, 152, page 1, snippet "Survey No: 152/4C". R01 appears the same way. Say that it was typed, not read by OCR.

## Languages
The selector is on /dashboard. Tamil and Hindi wording needs review by a native speaker.
