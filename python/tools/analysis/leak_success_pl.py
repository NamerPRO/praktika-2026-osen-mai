"""Count leak-detection successes across the 84 validated runs and compute p_L.

Run-level success (domain-aware):
  - metaspace_growth            -> H_meta == META_SUSPICION
  - native/offheap/thread       -> H_native.RESIDUAL_GROWTH
  - resource_leak               -> H_heap >= POTENTIAL_LEAK or H_native residual
  - heap_retention/unbounded/input/pressure -> H_heap >= POTENTIAL_LEAK

p_L = Beta^{-1}(0.05; k, n-k+1), p_L=0 if k=0, p_L=0.05^(1/n) if k=n.
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALPHA = 0.05


def betacf(a, b, x):
    MAXIT, EPS, FPMIN = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < EPS:
            break
    return h


def betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                  + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * betacf(a, b, x) / a
    return 1.0 - bt * betacf(b, a, 1.0 - x) / b


def beta_ppf(p, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if betai(a, b, mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def p_lower(k, n):
    if k <= 0:
        return 0.0
    if k >= n:
        return ALPHA ** (1.0 / n)
    return beta_ppf(ALPHA, k, n - k + 1)


def is_heap_verdict(v):
    return v in ("POTENTIAL_LEAK", "HIGH_SUSPICION")


def main():
    val = json.loads((ROOT / "reports/v10/stand_validation.json").read_text(encoding="utf-8"))
    apps = {r["scenario_id"]: r for r in
            csv.DictReader(open(ROOT / "catalog/apps.tsv", encoding="utf-8"), delimiter="\t")
            if r["scenario_type"] == "leak"}

    rows = []
    for r in val["rows"]:
        sid = r["scenario"]
        a = apps[sid]
        res = json.loads((ROOT / "runs/v10_batches" / r["batch"] / sid / "result.json")
                         .read_text(encoding="utf-8"))
        heap = is_heap_verdict(res["verdicts"]["H_heap"]["verdict"])
        meta = res["verdicts"]["H_meta"]["verdict"] == "META_SUSPICION"
        nat = bool(res["channels"]["H_native"].get("RESIDUAL_GROWTH"))
        g1_status = res["channels"]["G1"].get("status")
        meta_status = res["channels"]["H_meta"].get("status")
        native_status = res["channels"]["H_native"].get("status")
        cls = a["scenario_class"]
        if cls == "metaspace_growth":
            succ, channel = meta, "meta"
            basis = meta_status
            strict = succ and meta_status == "VALID"
        elif cls in ("native_fragmentation", "offheap_accumulation", "thread_leak"):
            succ, channel = nat, "native"
            basis = native_status
            strict = succ and native_status == "VALID"
        elif cls == "resource_leak":
            succ, channel = (heap or nat), "heap|native"
            valid = []
            if heap and g1_status == "VALID":
                valid.append("heap")
            if nat and native_status == "VALID":
                valid.append("native")
            basis = "|".join(valid) if valid else "none"
            strict = succ and bool(valid)
        else:
            succ, channel = heap, "heap"
            basis = g1_status
            strict = succ and g1_status == "VALID"
        rows.append({
            "scenario": sid, "class": cls, "combination": a["combination"],
            "heap": heap, "meta": meta, "native": nat,
            "success": succ, "channel": channel, "strict": strict,
            "channel_status": basis,
            "G1_status": g1_status, "H_meta_status": meta_status,
            "H_native_status": native_status,
            "H_heap": res["verdicts"]["H_heap"]["verdict"],
            "H_meta": res["verdicts"]["H_meta"]["verdict"],
            "RESIDUAL": nat,
            "S_g1": res["channels"]["G1"].get("S_g1_v2"),
            "S_meta": res["channels"]["H_meta"].get("S_meta"),
        })

    n = len(rows)
    k = sum(1 for x in rows if x["success"])
    k_strict = sum(1 for x in rows if x["strict"])
    k_heap = sum(1 for x in rows if x["heap"])
    heap_rows = [x for x in rows if x["channel"] == "heap"]
    k_heapdom = sum(1 for x in heap_rows if x["heap"])
    orig = [x for x in rows if x["scenario"] in
            ("LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098")]
    k_orig = sum(1 for x in orig if x["heap"])

    by_class = {}
    for x in rows:
        d = by_class.setdefault(x["class"], {"n": 0, "k": 0, "k_strict": 0})
        d["n"] += 1
        d["k"] += 1 if x["success"] else 0
        d["k_strict"] += 1 if x["strict"] else 0

    out = {
        "alpha": ALPHA,
        "note": ("domain-aware = любой доменный положительный канал, включая "
                 "UNCERTAIN; strict_valid = только VALID-каналы. p_L предполагает "
                 "биномиальную iid-выборку; корпус фиксированный и неоднородный."),
        "n": n, "k": k, "p_L": p_lower(k, n),
        "strict_valid": {"n": n, "k": k_strict, "p_L": p_lower(k_strict, n)},
        "domain_uncertain": k - k_strict,
        "heap_only": {"n": n, "k": k_heap, "p_L": p_lower(k_heap, n)},
        "heap_domain": {"n": len(heap_rows), "k": k_heapdom, "p_L": p_lower(k_heapdom, len(heap_rows))},
        "original_6": {"n": len(orig), "k": k_orig, "p_L": p_lower(k_orig, len(orig))},
        "by_class": by_class,
        "rows": rows,
    }
    dst = ROOT / "reports" / "v10"
    (dst / "LEAK-SUCCESS-PL.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# LEAK-SUCCESS-PL — успехи и p_L", "",
             f"p_L = Beta^-1(0.05; k, n-k+1); alpha=0.05.", "",
             "**Важно:** domain-aware включает каналы со статусом `UNCERTAIN`; "
             "`strict_valid` считает только `VALID`-каналы. Это разные метрики, "
             "и их нельзя смешивать.", "",
             "| срез | k/n | p_L |", "|---|---|---|",
             f"| domain-aware (все 84) | {k}/{n} | {p_lower(k, n):.4f} |",
             f"| strict VALID-каналы | {k_strict}/{n} | {p_lower(k_strict, n):.4f} |",
             f"| H_heap только (все 84) | {k_heap}/{n} | {p_lower(k_heap, n):.4f} |",
             f"| heap-домен | {k_heapdom}/{len(heap_rows)} | {p_lower(k_heapdom, len(heap_rows)):.4f} |",
             f"| исходные 6 v9 | {k_orig}/{len(orig)} | {p_lower(k_orig, len(orig)):.4f} |",
             "",
             f"Разница domain-aware и strict: **{k - k_strict}** успехов опираются на "
             "`UNCERTAIN`-каналы (native residual / metaspace). Они не равны "
             "подтверждённым срабатываниям.", "",
             "| класс | domain k/n | strict k/n |", "|---|---|---|"]
    for cls, d in sorted(by_class.items()):
        lines.append(f"| {cls} | {d['k']}/{d['n']} | {d['k_strict']}/{d['n']} |")
    lines += ["", "| сценарий | класс | domain | strict | статус канала | H_heap | H_meta | residual |",
              "|---|---|---|---|---|---|---|---|"]
    for x in rows:
        lines.append(f"| {x['scenario']} | {x['class']} | {x['success']} | {x['strict']} | "
                     f"{x['channel_status']} | {x['H_heap']} | {x['H_meta']} | {x['RESIDUAL']} |")
    (dst / "LEAK-SUCCESS-PL.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"domain-aware: {k}/{n}  p_L={p_lower(k, n):.4f}")
    print(f"strict VALID: {k_strict}/{n}  p_L={p_lower(k_strict, n):.4f}")
    print(f"H_heap only:  {k_heap}/{n}  p_L={p_lower(k_heap, n):.4f}")
    print(f"heap-domain:  {k_heapdom}/{len(heap_rows)}  p_L={p_lower(k_heapdom, len(heap_rows)):.4f}")
    print(f"original 6:   {k_orig}/{len(orig)}  p_L={p_lower(k_orig, len(orig)):.4f}")
    print("by class:", {c: f"{d['k']}/{d['n']} (strict {d['k_strict']}/{d['n']})"
                        for c, d in sorted(by_class.items())})


if __name__ == "__main__":
    main()
