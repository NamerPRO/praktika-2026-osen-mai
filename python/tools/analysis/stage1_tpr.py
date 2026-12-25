#!/usr/bin/env python3
"""Stage 1 на откалиброванном корпусе: TPR (p_L) и FPR (p_U).

n для TPR = число СЦЕНАРИЕВ (5 принятых, 098 отдельно, 6 combined), НЕ 30 точек.
FPR — benign-серия v7 (1800 с, 512m, 100 окон).
"""
import glob
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGE1 = os.path.join(ROOT, "runs", "v9_stage1")
BENIGN = os.path.join(ROOT, "runs", "verify_20261203_140113")
ACCEPTED = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024"]
COMBINED = "LEAK_098"
ALARM = {"POTENTIAL_LEAK", "HIGH_SUSPICION"}


def cp_lower(k, n, a=0.05):
    if n <= 0 or k <= 0:
        return 0.0
    from scipy.stats import beta
    return float(beta.ppf(a, k, n - k + 1))


def cp_upper(k, n, a=0.05):
    if n <= 0:
        return float("nan")
    if k >= n:
        return 1.0
    if k == 0:
        return 1 - a ** (1.0 / n)
    from scipy.stats import beta
    return float(beta.ppf(1 - a, k + 1, n - k))


def load(p):
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def row(s):
    d = load(os.path.join(STAGE1, s, "result.json"))
    if not d:
        return {"scenario": s, "verdict": None, "detected": None}
    hv = (d.get("verdicts") or {}).get("H_heap") or {}
    g1 = (d.get("channels") or {}).get("G1") or {}
    g2 = (d.get("channels") or {}).get("G2") or {}
    q = g1.get("Q") or {}
    return {
        "scenario": s, "verdict": hv.get("verdict"), "path": hv.get("path"),
        "score": hv.get("score"), "k": hv.get("k"),
        "detected": hv.get("verdict") in ALARM,
        "g1_status": g1.get("status"), "nGc": g1.get("nGc"),
        "S_g1_v2": g1.get("S_g1_v2"), "S_g2": g2.get("S_g2"),
        "q_state": q.get("ciState"),
        "stage2": (d.get("stage2") or {}).get("reason"),
    }


def main():
    rows = [row(s) for s in ACCEPTED + [COMBINED]]
    lab = [r for r in rows if r["scenario"] in ACCEPTED]
    k5 = sum(1 for r in lab if r["detected"])
    n5 = len(lab)
    all_rows = rows
    k6 = sum(1 for r in rows if r["detected"])
    n6 = len(rows)

    fp = 0
    n_b = 0
    fp_ids = []
    if os.path.isdir(BENIGN):
        for f in glob.glob(os.path.join(BENIGN, "*", "result.json")):
            d = json.load(open(f, encoding="utf-8"))
            hv = (d.get("verdicts") or {}).get("H_heap") or {}
            mv = (d.get("verdicts") or {}).get("H_meta") or {}
            n_b += 1
            if hv.get("verdict") in ALARM or mv.get("verdict") == "META_SUSPICION":
                fp += 1
                fp_ids.append(d.get("scenarioId"))

    print("=== Stage 1 на откалиброванном корпусе ===")
    for r in rows:
        print("  %-9s verdict=%-15s path=%-10s score=%s S_g1v2=%s S_g2=%s nGc=%s q=%s"
              % (r["scenario"], r["verdict"], r.get("path"),
                 round(r.get("score"), 4) if r.get("score") is not None else None,
                 round(r.get("S_g1_v2"), 4) if r.get("S_g1_v2") is not None else None,
                 round(r.get("S_g2"), 4) if r.get("S_g2") is not None else None,
                 r.get("nGc"), r.get("q_state")))
    print("\nTPR (5 принятых): %d/%d = %.3f, p_L(95%%)=%.3f"
          % (k5, n5, k5 / n5, cp_lower(k5, n5)))
    print("TPR (6, вкл. 098): %d/%d = %.3f, p_L(95%%)=%.3f"
          % (k6, n6, k6 / n6, cp_lower(k6, n6)))
    print("FPR (benign v7): %d/%d = %.4f, p_U(95%%)=%.4f" %
          (fp, n_b, fp / n_b if n_b else 0, cp_upper(fp, n_b)))

    doc = {"stage1_rows": rows,
           "tpr_accepted": {"k": k5, "n": n5, "tpr": k5 / n5, "p_L_95": cp_lower(k5, n5)},
           "tpr_combined": {"k": k6, "n": n6, "tpr": k6 / n6, "p_L_95": cp_lower(k6, n6)},
           "fpr_benign": {"k": fp, "n": n_b, "fpr": fp / n_b if n_b else None,
                          "p_U_95": cp_upper(fp, n_b), "fp": fp_ids}}
    out = os.path.join(ROOT, "reports", "v9_stage1", "stage1_tpr_fpr.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("written:", out)


if __name__ == "__main__":
    main()