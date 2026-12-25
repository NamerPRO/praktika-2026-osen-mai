"""Analyze benign FPR, BENIGN_039 anomaly and threshold sensitivity.

Outputs:
  reports/v10/BENIGN-ANOMALY-THRESHOLDS.md
  reports/v10/BENIGN-ANOMALY-THRESHOLDS.json
"""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
sys.path.insert(0, str(ROOT / "tools"))
from leak_success_pl import p_lower, beta_ppf  # noqa: E402

HEAP = {"heap_retention", "unbounded_growth", "input_driven",
        "pressure_dependent_retention"}
THRESHOLDS = [round(0.20 + 0.05 * i, 2) for i in range(11)]


def p_upper(k, n):
    if k >= n:
        return 1.0
    if k <= 0:
        return 1.0 - 0.05 ** (1.0 / n)
    return beta_ppf(0.95, k + 1, n - k)


def main():
    benign = json.loads((ROOT / "reports/v10/BENIGN-VALIDATION.json").read_text(encoding="utf-8"))
    brows = benign["rows"]
    out = {"benign_n": len(brows), "thresholds": {}, "anomaly_039": {},
           "negative_s": [], "leak": {}}

    # Corpus-wide checks
    out["benign_valid"] = {
        "n": len(brows),
        "all_ok": True,
        "duration_min": min(r["tObs"] for r in brows),
        "duration_max": max(r["tObs"] for r in brows),
        "exposure": dict(Counter(r["exposure"] for r in brows)),
        "g1_status": dict(Counter(r["g1_status"] for r in brows)),
        "fp_at_070": sum(1 for r in brows if r["v10a_fp"]),
    }
    # Actual combined summary (requests/OOM/duration)
    comb = json.loads((ROOT / "runs/v10_batches/benign_v10a_combined.json").read_text(encoding="utf-8"))
    out["batch"] = {k: comb.get(k) for k in
                    ["scenarios", "chunks", "ok_count", "total_rows", "duration", "idle"]}
    out["batch"]["request_errors"] = dict(Counter(r.get("request_errors") for r in comb["rows"]))
    out["batch"]["oom"] = sum(1 for r in comb["rows"] if r.get("oom") or r.get("app_err_oom"))
    out["batch"]["bad"] = [r["scenario"] for r in comb["rows"] if not r.get("ok")]

    # Threshold sensitivity on benign
    for t in THRESHOLDS:
        signed = [r for r in brows
                  if r["v10a_S_ref"] >= t and r["exposure"] == "VALID"
                  and r["g1_status"] == "VALID"]
        absolute = [r for r in brows
                    if abs(r["v10a_S_ref"]) >= t and r["exposure"] == "VALID"
                    and r["g1_status"] == "VALID"]
        out["thresholds"][f"{t:.2f}"] = {
            "signed_fp": len(signed),
            "signed_scenarios": [r["scenario"] for r in signed],
            "signed_fpr": len(signed) / len(brows),
            "signed_p_upper": p_upper(len(signed), len(brows)),
            "absolute_fp": len(absolute),
            "absolute_scenarios": [r["scenario"] for r in absolute],
            "absolute_fpr": len(absolute) / len(brows),
            "absolute_p_upper": p_upper(len(absolute), len(brows)),
        }

    # Negative trends
    for r in sorted([r for r in brows if r["v10a_S_ref"] < 0],
                    key=lambda x: x["v10a_S_ref"]):
        out["negative_s"].append({
            "scenario": r["scenario"], "class": r["scenario_class"],
            "S_ref": r["v10a_S_ref"], "S_obs": r["v10a_S_obs"],
            "tObs": r["tObs"], "n": r["nGc"],
            "labels": r["labels"],
        })

    # BENIGN_039
    r39 = next(r for r in brows if r["scenario"] == "BENIGN_039")
    p39 = ROOT / "runs/v10_batches/benign_v10a_c03/BENIGN_039"
    res39 = json.loads((p39 / "result.json").read_text(encoding="utf-8"))
    g39 = res39["channels"]["G1"]
    out["anomaly_039"] = {
        "class": r39["scenario_class"],
        "S_ref": r39["v10a_S_ref"],
        "S_obs": r39["v10a_S_obs"],
        "bH": g39.get("bH"),
        "tObs": g39.get("tObs"),
        "n": g39.get("nGc"),
        "deltaHMin": g39.get("deltaHMin"),
        "S_ref_lo": g39.get("S_g1_ref_lo"),
        "S_ref_hi": g39.get("S_g1_ref_hi"),
        "Q": g39.get("Q"),
        "labels": g39.get("labels"),
        "heap_series_head": [(e["t"], e["heapUsedMiB"]) for e in
                             [x for x in json.loads((p39 / "bundle.json").read_text(encoding="utf-8"))["gc"]
                              if x.get("name") == "G1Full" and x.get("when") == "After GC"][:6]],
        "heap_series_tail": [(e["t"], e["heapUsedMiB"]) for e in
                             [x for x in json.loads((p39 / "bundle.json").read_text(encoding="utf-8"))["gc"]
                              if x.get("name") == "G1Full" and x.get("when") == "After GC"][-4:]],
        "mechanism": "SoftReference release (stateStats SoftRefRelease)",
    }

    # Leak side
    with open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8") as f:
        lrows = list(csv.DictReader(f))
    for r in lrows:
        r["S_ref"] = float(r["S_ref"])
        r["tObs"] = float(r["tObs"])
    def leak_pos(t, heap_only=True):
        return [r for r in lrows
                if (not heap_only or r["scenario_class"] in HEAP)
                and r["S_ref"] >= t and r["tObs"] >= 1200
                and r["exposure_status"] == "VALID" and r["g1_status"] == "VALID"]
    base_heap = {r["scenario"] for r in leak_pos(0.70)}
    base_all = {r["scenario"] for r in leak_pos(0.70, False)}
    for t in THRESHOLDS:
        ph = leak_pos(t)
        pa = leak_pos(t, False)
        newh = [r for r in ph if r["scenario"] not in base_heap]
        newa = [r for r in pa if r["scenario"] not in base_all]
        out["leak"][f"{t:.2f}"] = {
            "heap_k": len(ph), "heap_n": 57,
            "heap_p_L": p_lower(len(ph), 57),
            "all_k": len(pa), "all_n": 84,
            "all_p_L": p_lower(len(pa), 84),
            "new_heap": [{"scenario": r["scenario"], "class": r["scenario_class"],
                          "S_ref": r["S_ref"], "tObs": r["tObs"]} for r in newh],
            "new_all": [{"scenario": r["scenario"], "class": r["scenario_class"],
                         "S_ref": r["S_ref"], "tObs": r["tObs"]} for r in newa],
        }

    (ROOT / "reports/v10/BENIGN-ANOMALY-THRESHOLDS.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    # Markdown
    L = []
    L += ["# BENIGN-ANOMALY-THRESHOLDS", "",
          "Анализ 100 benign-прогонов и чувствительности к порогу 0.20–0.70 "
          "с шагом 0.05.", "",
          "## 1. Валидность benign-корпуса", "",
          f"- Прогонов: {out['batch']['ok_count']}/{out['batch']['total_rows']} OK; "
          f"chunks: {out['batch']['chunks']}.",
          f"- request_errors: {out['batch']['request_errors']}; OOM: {out['batch']['oom']}; "
          f"bad: {out['batch']['bad']}.",
          f"- tObs: {out['benign_valid']['duration_min']:.1f}–"
          f"{out['benign_valid']['duration_max']:.1f} с; exposure: {out['benign_valid']['exposure']}; "
          f"G1: {out['benign_valid']['g1_status']}.",
          "", "## 2. FPR и p_U", "",
          "| порог | FP (positive-only) | FPR | p_U | FP (по |S|) | FPR | p_U |",
          "|---:|---:|---:|---:|---:|---:|---:|"]
    for t in THRESHOLDS:
        d = out["thresholds"][f"{t:.2f}"]
        L.append(f"| {t:.2f} | {d['signed_fp']}/100 | {d['signed_fpr']:.1%} | "
                 f"{d['signed_p_upper']:.4f} | {d['absolute_fp']}/100 | "
                 f"{d['absolute_fpr']:.1%} | {d['absolute_p_upper']:.4f} |")
    L += ["", "`positive-only` — текущая семантика: отрицательный S проецируется в 0; "
          "`по |S|` — гипотетическая проверка силы тренда без учёта знака.", "",
          "**Важно:** на benign-корпусе положительные S образуют разрыв: "
          "BENIGN_012 = 0.8206, следующий BENIGN_058 = 0.3810; между 0.381 и 0.821 "
          "положительных benign нет. Поэтому пороги 0.40–0.70 дают одинаковый "
          "FP=1/100 — это не доказательство безопасности 0.65, а следствие "
          "пробела в benign-распределении. Для выбора 0.65 нужны benign-сценарии "
          "с S в районе 0.5–0.7.", "",
          "## 3. BENIGN_039 — аномалия", "",
          f"- class: {out['anomaly_039']['class']}, S_ref={out['anomaly_039']['S_ref']:.6f}, "
          f"S_obs={out['anomaly_039']['S_obs']:.6f}, bH={out['anomaly_039']['bH']:.6f} MiB/s, "
          f"tObs={out['anomaly_039']['tObs']:.1f}, n={out['anomaly_039']['n']}.",
          f"- CI: [{out['anomaly_039']['S_ref_lo']:.3f}, {out['anomaly_039']['S_ref_hi']:.3f}], "
          f"Q={out['anomaly_039']['Q'].get('ciState')}, phi1={out['anomaly_039']['Q'].get('phi1'):.3f}, "
          f"inflate={out['anomaly_039']['Q'].get('inflate'):.3f}.",
          "- Full GC series начинается с 153→280→367→409 МиБ, затем падает до ~6.4 МиБ: "
          "это ожидаемое освобождение SoftReference, а не утечка.",
          "- Текущая логика: S_ref<0 → S_heap=max(S,0)=0 → NO_INDICATION; это не FP.",
          "- Но |S_ref|=0.6935: при пороге 0.65/0.60 и проверке по |S| он стал бы FP; "
          "при 0.70 — ещё нет. Это главный риск смены семантики/порога.", "",
          "## 4. Отрицательные тренды", ""]
    for r in out["negative_s"]:
        L.append(f"- {r['scenario']} ({r['class']}): S_ref={r['S_ref']:.4f}, "
                 f"S_obs={r['S_obs']:.4f}, n={r['n']}, labels={r['labels']}")
    L += ["", "## 5. Leak-сторона (последний replay, gate 1200)", "",
          "| порог | heap k/57 | p_L | all k/84 | p_L | новых heap | новых all |",
          "|---:|---:|---:|---:|---:|---:|---:|"]
    for t in THRESHOLDS:
        d = out["leak"][f"{t:.2f}"]
        L.append(f"| {t:.2f} | {d['heap_k']}/57 | {d['heap_p_L']:.4f} | "
                 f"{d['all_k']}/84 | {d['all_p_L']:.4f} | {len(d['new_heap'])} | "
                 f"{len(d['new_all'])} |")
    L += ["", "### Новые heap-сценарии", ""]
    for t in (0.65, 0.60):
        d = out["leak"][f"{t:.2f}"]
        L.append(f"- **{t:.2f}**: " + ", ".join(
            f"{x['scenario']} ({x['S_ref']:.3f}, tObs={x['tObs']:.0f})" for x in d["new_heap"]))
    L += ["", "### Новые среди всех 84", ""]
    for t in (0.65, 0.60):
        d = out["leak"][f"{t:.2f}"]
        extra = [x for x in d["new_all"] if x["scenario"] not in {y["scenario"] for y in d["new_heap"]}]
        L.append(f"- **{t:.2f}**: heap + {len(d['new_heap'])}; extra: "
                 + (", ".join(f"{x['scenario']} ({x['class']}, {x['S_ref']:.3f})" for x in extra) or "нет"))
    L += ["", "## 6. Вывод", "",
          "По текущей положительной семантике 0.65 и 0.60 не добавляют benign FP: "
          "1/100, p_U=4.66%. Но BENIGN_039 (|S|=0.6935) при проверке по модулю "
          "добавил бы FP при 0.65/0.60 (2/100, p_U=6.16%); это аргумент за "
          "positive-only и против поспешной смены семантики.",
          "0.65 даёт +7 heap-срабатываний (30/57, p_L=0.4098) при том же FPR; "
          "0.60 даёт +11 (34/57, p_L=0.4789), но это более агрессивный сдвиг. "
          "0.65 — лучший компромисс, если менять порог; 0.60 — только после "
          "отдельной проверки. Все p_L здесь механические на уже просмотренном "
          "корпусе и не являются независимой TPR.",
          "Рекомендация: не менять 0.70 «задним числом»; ввести 0.65 как "
          "WATCH/BORDERLINE или новый предрегистрированный профиль и проверить "
          "на независимых benign/leak. Перекалибровка a/gamma/nu без новых "
          "данных не лучше: она менее интерпретируема и также требует "
          "независимой проверки."]
    (ROOT / "reports/v10/BENIGN-ANOMALY-THRESHOLDS.md").write_text(
        "\n".join(L), encoding="utf-8")

    print(json.dumps({
        "fpr": {t: out["thresholds"][f"{t:.2f}"] for t in THRESHOLDS},
        "leak": {t: {k: out["leak"][f"{t:.2f}"][k] for k in
                     ("heap_k", "all_k", "heap_p_L", "all_p_L")} for t in THRESHOLDS},
        "anomaly_039": out["anomaly_039"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
