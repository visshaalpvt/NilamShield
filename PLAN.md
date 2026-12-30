# Evidence intelligence plan
Schema v1.0 has not been supplied, so compatibility of these additive tables is unconfirmed. Existing tables and R01-R09 do not change.
| Phase | Scope | New tables | Depends on |
|---|---|---|---|
| 1 (built) | OCR suggestions, coordinator confirmation | suggestion | Tesseract, pdftoppm |
| 2 | Gallery; duplicate-image and metadata review signals | review_signal | Real photos for thresholds |
| 3 | Damage observations, human confirmed; no loss percentages | observation | Model and licence evaluation |
| 4 | Tamil speech to draft fields; manual fallback | voice_draft | Tamil samples, model evaluation |
| 5 | Weather context with source and retrieval time | context_record | Provider and terms |
| 6 | Case summary and follow-ups | followup | Schema v1.0 |
Zoho sync and the schema audit wait for account access and the original files.
