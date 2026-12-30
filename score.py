import csv, sys, collections
def load(p): return list(csv.DictReader(open(p, encoding="utf-8")))
def score(gt_path, findings_path, gaps_path=None):
    gt = load(gt_path); pred = set()
    for r in load(findings_path): pred.add((r["Case_ID"], r["Rule_Code"]))
    if gaps_path:
        for r in load(gaps_path):
            d = r["Description"]
            code = "R06" if "Missing field" in d else "R09" if "Missing document" in d else None
            if code: pred.add((r["Case_ID"], code))
    pos = [g for g in gt if g["record_type"] in ("finding", "gap")]
    tp = 0; fn = []; matched = set()
    for g in pos:
        keys = {(g["case_id"], g["rule_code"])}
        if g["pair_case_id"]: keys.add((g["pair_case_id"], g["rule_code"]))
        hit = keys & pred
        if hit: tp += 1; matched |= hit
        else: fn.append(g["issue_id"])
    probes = {(g["case_id"], g["rule_code"]) for g in gt if g["record_type"] == "known_false_positive"}
    fp = sorted(pred - matched - probes)
    probe_flags = sorted(pred & probes)
    P = tp / (tp + len(fp)) if tp + len(fp) else 0
    R = tp / len(pos) if pos else 0
    print(f"Planted: {len(pos)}  TP: {tp}  FN: {len(fn)} {fn}  FP: {len(fp)} {fp}")
    print(f"Precision: {P:.2f}  Recall: {R:.2f}")
    print(f"Known-limitation probes flagged: {len(probe_flags)}/{len(probes)} {probe_flags}")
if __name__ == "__main__":
    score(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
