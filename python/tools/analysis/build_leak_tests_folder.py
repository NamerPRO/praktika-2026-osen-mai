# -*- coding: utf-8 -*-
"""Collect latest valid leak measurements into LEAK_TESTS/ (84 scenarios)."""
import csv
import json
import shutil
import time
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
OUT = ROOT / "LEAK_TESTS"
RUNS = ROOT / "runs" / "v10_batches"
SKIP_NAMES = {"app.jfr.tmp"}


def main():
    sv = json.loads((ROOT / "reports/v10/stand_validation.json").read_text(encoding="utf-8"))
    rows = sv["rows"]
    replay = {r["scenario"]: r for r in csv.DictReader(
        open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8"))}
    catalog = {x["scenario_id"]: x for x in json.loads(
        (ROOT / "catalog/index.json").read_text(encoding="utf-8"))}

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    manifest = []
    total_bytes = 0
    copied_files = 0
    t0 = time.time()
    for idx, r in enumerate(sorted(rows, key=lambda x: x["scenario"]), 1):
        sid = r["scenario"]
        batch = r["batch"]
        src = RUNS / batch / sid
        dst = OUT / sid
        dst.mkdir(parents=True, exist_ok=True)
        for f in sorted(src.iterdir()):
            if not f.is_file() or f.name in SKIP_NAMES:
                continue
            shutil.copy2(f, dst / f.name)
            total_bytes += f.stat().st_size
            copied_files += 1
        cat = catalog.get(sid, {})
        v10 = replay.get(sid, {})
        manifest.append({
            "scenario_id": sid,
            "latest_batch": batch,
            "ok": r["ok"],
            "g1": r["G1"],
            "scenario_class": cat.get("scenario_class"),
            "leak_types": "; ".join(cat.get("leak_types") or []),
            "memory_domain": "; ".join(cat.get("expected_memory_domain") or []),
            "v9_verdict": r["verdict"],
            "v9_S": r["S"],
            "v9_bH": r["bH"],
            "v9_n_full": r["nGc"],
            "v10a_verdict": v10.get("new_verdict"),
            "v10a_S_ref": v10.get("S_ref"),
            "v10a_bH": v10.get("bH"),
            "v10a_tObs": v10.get("tObs"),
            "v10a_exposure": v10.get("exposure_status"),
            "v10a_g1_status": v10.get("g1_status"),
            "files": sorted(f.name for f in dst.iterdir() if f.is_file()),
        })
        if idx % 10 == 0 or idx == len(rows):
            print(f"[{idx:02d}/{len(rows)}] {sid} batch={batch} "
                  f"copied={copied_files} files, {total_bytes/2**30:.2f} GiB, "
                  f"{time.time()-t0:.1f}s", flush=True)

    # Root-level summary copies for convenience.
    for name in ("V10A-REPLAY.csv", "V10A-REPLAY.md"):
        shutil.copy2(ROOT / "reports/v10" / name, OUT / name)
    shutil.copy2(ROOT / "reports/v10/stand_validation.json",
                 OUT / "stand_validation.json")

    cols = ["scenario_id", "latest_batch", "scenario_class", "leak_types",
            "memory_domain", "ok", "g1", "v9_verdict", "v9_S", "v9_bH",
            "v9_n_full", "v10a_verdict", "v10a_S_ref", "v10a_bH", "v10a_tObs",
            "v10a_exposure", "v10a_g1_status", "files"]
    with (OUT / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for m in manifest:
            r = dict(m)
            r["files"] = ";".join(m["files"])
            w.writerow(r)
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    classes = {}
    for m in manifest:
        classes[m["scenario_class"]] = classes.get(m["scenario_class"], 0) + 1
    summary = {
        "scenarios": len(manifest),
        "files_copied": copied_files,
        "bytes_copied": total_bytes,
        "gib_copied": round(total_bytes / 2**30, 3),
        "classes": classes,
        "all_ok": all(m["ok"] for m in manifest),
        "all_g1_valid": all(m["g1"] == "VALID" for m in manifest),
        "excluded_temporary": sorted(SKIP_NAMES),
        "note": "Latest valid full run per scenario from reports/v10/stand_validation.json; "
                "original run artifacts plus updated V10-A replay summary.",
    }
    (OUT / "SUMMARY.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    readme = f"""# LEAK_TESTS — последние валидные замеры leak-сценариев

Папка собрана из последних валидных полных прогонов 84 leak-сценариев
(`reports/v10/stand_validation.json`, 84/84 OK, G1=VALID).

## Состав

- `LEAK_<id>/` — 84 папки последних прогонов (по одной на сценарий):
  `result.json` (исходный результат v9/F0), `bundle.json`, `metadata.json`,
  `info.json`, `app.out.log`, `app.err.log`, `collector.out.log`,
  `collector.err.log`, `_runner.log`, `app.jfr`, `app.retention.jfr`
  (где был создан), `raw_samples.jsonl`.
- `manifest.csv` / `manifest.json` — сводка по 84 сценариям: последний batch,
  класс, домены памяти, leak_types, v9 и v10-A вердикты, S_ref, bH, tObs,
  exposure, список файлов.
- `V10A-REPLAY.csv` / `V10A-REPLAY.md` — последний replay-расчёт v10-A по
  сохранённым bundle (порог 0.26).
- `stand_validation.json` — исходный список последних валидных прогонов.
- `SUMMARY.json` — итоговые счётчики.

## Проверка состава

- Всего leak-сценариев: **84**.
- 57 входят в heap-метрику G1: `heap_retention` 27, `unbounded_growth` 26,
  `input_driven` 2, `pressure_dependent_retention` 2.
- 27 относятся к другим классам: `resource_leak` 10, `offheap_accumulation` 7,
  `metaspace_growth` 5, `thread_leak` 3, `native_fragmentation` 2.
- 26 — это `unbounded_growth` (heap-класс), а не Native.
- Скопировано файлов: {copied_files}, объём: {total_bytes/2**30:.2f} GiB.
- Временный `app.jfr.tmp` не копировался.

Внутри `LEAK_<id>/result.json` сохранён исходный результат прогона
(`stage1-1.0`); актуальные оценки v10-A (S_ref, exposure, verdict) лежат в
`manifest.csv` и `V10A-REPLAY.csv`.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
