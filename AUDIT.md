# NilamShield consistency audit, 26 December 2026
Sources used: written build prompt, dataset README, CSVs, score.py.
**Not available, so not audited:** locked schema v1.0, blueprint, Deluge files, documents/. "Matches" below never means matches those.

## Fixed now (no schema change)
| Severity | Mismatch | Why it matters | Fix | Test |
|---|---|---|---|---|
| High | R01-R04 and R08 compared two fields of one document | Breaks the two-source guard | Evidence IDs must differ | test_audit: same document |
| High | Finding rows could be updated, deleted or replaced; REPLACE also bypassed decision/audit triggers | Snapshots and history not protected | Triggers plus recursive_triggers | test_audit: snapshot |
| High | Superseded findings and their decisions vanished from review; screen showed live values | Looks like history was erased | List as superseded, show snapshot, block new decisions | test_intake |
| High | Duplicate check ignored imported cases | A second case for one parcel could be created | Compare all cases, split "survey/subdivision" | test_audit: duplicate |

## Open
| Severity | Mismatch | Why it matters | Required fix | Schema change | Test needed |
|---|---|---|---|---|---|
| Critical for real data | No login or roles; names are typed | Anyone at this computer can read and decide | Authentication | User table | Role access tests |
| Medium | R07 ignores farmer and year; the intake duplicate check includes farmer | May flag owner and sharecropper, or different years | Confirm against Deluge | Maybe period fields | Cross-farmer, cross-year |
| Medium | R05 checks month only | A wrong year passes | Compare with case period | Imported cases lack period | Year boundary, Samba |
| Medium | Withdrawn consent stops new data, not reconciliation or viewing | May exceed consent | Policy decision | None | Withdrawal access |
| Medium | Only latest consent is stored (changes are in audit text) | Weak consent history | Consent event table | Yes, additive | History |
| Medium | Activity log is free text, no case or actor columns; import not logged | Cannot produce a case timeline | Structured columns | Yes, additive | Per-case log |
| Medium | Case status, health score absent for new cases; review status only derived from decisions | Spec fields missing | Confirm in schema v1.0 | Unknown | Field mapping |
| Medium | Constraints for two distinct fields are in code, not the database | Direct writes can bypass | Field A/B columns with checks | Yes | Constraint test |
| Medium | Correct-then-revert revives an old finding and its decisions | May need fresh review | Confirm Deluge behaviour | Maybe | Revert |
| Medium | Zoho: map lacks finding, decision, activity; external_id is unused | Not ready to sync | Map after real forms are seen | None yet | Real API tests |
| Low | Cultivation record from intake has no file but satisfies R09 (dataset does the same) | Gap may be hidden | Confirm | None | Fileless evidence |

## Assumptions to confirm
Holder types; rice and nel mean paddy; leading zeros ignored in survey and subdivision (added after seeing a scorer false flag); name word order ignored; R05 uses the first season field; R07 key is survey, subdivision, crop, season; required fields and documents follow the dataset README; table and column names are mine, not Creator link names.

## Checklist items that cannot be completed
Creator form/field comparison (item 1), lookups (2) and Deluge rule comparison (5) need the missing files. No Zoho compatibility is claimed.
