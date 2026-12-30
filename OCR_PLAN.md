# Next milestone: extraction (not implemented)
Upload -> background job -> text layer or OCR (Tesseract baseline, to be evaluated) -> `suggestion` table (evidence_id, field, value, page, bbox, snippet, engine version, confidence).
A coordinator accepts or edits a suggestion; only then is an ExtractedField created, so rules never read unconfirmed output.
Reuse the case permission checks. Run locally; send no documents to outside services. Never read ground_truth.csv. Tamil stays unclaimed until tested on real samples.
