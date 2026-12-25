"""Build leak.zip with all 84 successful experiments, docs, code and reports.

Raw app.jfr/app.retention.jfr/raw_samples.jsonl are NOT embedded (18+ GiB);
their paths/sizes are listed in JFR_MANIFEST.csv.
"""
import csv
import json
import os
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = Path(os.environ["TEMP"]) / "leak_pack"
ZIP = ROOT / "leak.zip"

DOCS = [
    "Final4.md", "STAND-GUARANTEE-v10.md", "CORPUS-CALIBRATION-v10.md",
    "LEAK-SUCCESS-PL.md", "reports/v10/LEAK-SUCCESS-PL.md", "reports/v10/STAND-VALIDATION-v10.md", "POSSIBLE-SLOWLY-LEAK-IMPLEMENTATION.md",
    "V10-PLAN-REVIEW.md", "V10-IMPLEMENTATION.md",
    "V10-A-INTEGRATION-SPEC.md", "BENIGN-VALIDATION-PLAN.md", "ANSWERS.md",
    "EXPERIMENT-4.docx",
    "EXPERIMENT-5.docx",
    "EXPERIMENT-PRE-FINAL.docx",
    "PROOF-JMC-OFFLINE-COMPUTATION.md", "JMC-REAL-RUN-v9.md",
    "VERDICT-DETECTOR-VS-JMC.md", "STAND-READINESS-AUDIT.md",
    "Final3.md", "LEAK-CORPUS-v9.md", "CORPUS-FREEZE-v9.md",
    "STAGE1-TPR-FPR-v9.md", "CALIBRATION-RESULT-v9.md",
    "LEAK-ARGUMENTS.md",
]
CODE = [
    # full detector + appkit sources (the previous archive lacked G1/Decision/
    # LoadMatcher and therefore could not be audited end-to-end)
    "java/src/lab/detector",
    "java/src/lab/appkit",
    "java/src/apps",
    "newtests",
    "scripts",
    "tools",
    "catalog",
]
REPORTS = [
    "reports/v10/stand_validation.json",
    "reports/v10/STAND-VALIDATION-v10.md",
    "reports/v10/LEAK-SUCCESS-PL.json",
    "reports/v10/LEAK-SUCCESS-PL.md",
    "reports/v10/REVIEW-AUDIT.md",
    "reports/v10/V10A-REPLAY.csv",
    "reports/v10/V10A-REPLAY.md",
    "reports/v10/V10A-AUDIT.md",
    "reports/v10/V10A-AUDIT.json",
    "reports/v10/V10A-FREEZE.json",
    "reports/v10/BENIGN-VALIDATION.md",
    "reports/v10/BENIGN-VALIDATION.json",
    "reports/v10/BENIGN-ANOMALY-THRESHOLDS.md",
    "reports/v10/BENIGN-ANOMALY-THRESHOLDS.json",
    "reports/v10/THRESHOLD-CLOUD.png",
    "reports/v10/THRESHOLD-CLOUD-NEWTESTS.png",
    "reports/v10/CLUSTER-THRESHOLD.md",
    "reports/v10/CLUSTER-THRESHOLD.json",
    "newtests/RESULTS-newtests_full.md",
    "newtests/RESULTS-newtests_full.json",
    "newtests/RESULTS-newtests_full.csv",
    "reports/fpr_experiment/fpr_summary_v6_fix.json",
    "reports/v9_stage1/jmc_recompute.json",
    "reports/v9_stage1/jmc_real_all_rules.tsv",
    "reports/v9_stage1/stage1_tpr_fpr.json",
    "reports/v9_stage1/summary.csv",
    "reports/v9_stage1/corpus_calibration_v10.csv",
]
RUN_FILES = ["result.json", "bundle.json", "metadata.json", "info.json",
             "app.out.log", "app.err.log", "collector.out.log",
             "collector.err.log", "_runner.log"]
RAW_FILES = ["app.jfr", "app.retention.jfr", "raw_samples.jsonl"]


def copy_rel(rel, subdir):
    src = ROOT / rel
    if not src.exists():
        return False
    dst = STAGE / subdir / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def copy_code(rel):
    """Copy a file or tree under code/, preserving its repository path."""
    src = ROOT / rel
    if not src.exists():
        return False
    dst = STAGE / "code" / rel
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return True


def main():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    (STAGE / "docs").mkdir(parents=True)
    (STAGE / "code").mkdir(parents=True)
    (STAGE / "reports").mkdir(parents=True)
    (STAGE / "experiments").mkdir(parents=True)

    for d in DOCS:
        copy_rel(d, "docs")
    ext = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\готовые-части\2 - экспериментальный стенд этапа 1\с утечками\LEAK_EXPEREMENT_DESCRIPTION.md")
    if ext.exists():
        shutil.copy2(ext, STAGE / "docs" / "LEAK_EXPERIMENT_DESCRIPTION.md")
    for c in CODE:
        copy_code(c)
    for r in REPORTS:
        copy_rel(r, "reports")

    val = json.loads((ROOT / "reports/v10/stand_validation.json").read_text(encoding="utf-8"))
    pl = json.loads((ROOT / "reports/v10/LEAK-SUCCESS-PL.json").read_text(encoding="utf-8"))

    raw_rows = []
    copied = 0
    for r in val["rows"]:
        sid, batch = r["scenario"], r["batch"]
        src = ROOT / "runs/v10_batches" / batch / sid
        dst = STAGE / "experiments" / sid
        dst.mkdir(parents=True, exist_ok=True)
        for fn in RUN_FILES:
            p = src / fn
            if p.exists():
                shutil.copy2(p, dst / fn)
        (dst / "RUN_SOURCE.txt").write_text(
            f"batch={batch}\nscenario={sid}\n"
            f"raw_jfr={src / 'app.jfr'}\n"
            f"raw_retention={src / 'app.retention.jfr'}\n"
            f"raw_samples={src / 'raw_samples.jsonl'}\n", encoding="utf-8")
        for fn in RAW_FILES:
            p = src / fn
            if p.exists():
                raw_rows.append([sid, batch, fn, p.stat().st_size, str(p)])
        copied += 1

    # New control package: 10 scenarios run in one parallel batch.
    nt_path = ROOT / "newtests/RESULTS-newtests_full.json"
    nt_rows = json.loads(nt_path.read_text(encoding="utf-8"))["rows"] if nt_path.exists() else []
    for r in nt_rows:
        sid = r["scenario"]
        run_dir = r["run"]
        src = ROOT / "runs/v10_batches/newtests_full" / run_dir
        dst = STAGE / "experiments" / sid
        dst.mkdir(parents=True, exist_ok=True)
        for fn in RUN_FILES:
            p = src / fn
            if p.exists():
                shutil.copy2(p, dst / fn)
        (dst / "RUN_SOURCE.txt").write_text(
            f"batch=newtests_full\nscenario={sid}\nrun={run_dir}\n"
            f"raw_jfr={src / 'app.jfr'}\n"
            f"raw_retention={src / 'app.retention.jfr'}\n"
            f"raw_samples={src / 'raw_samples.jsonl'}\n", encoding="utf-8")
        copied += 1

    # per-batch summaries used
    for b in sorted({r["batch"] for r in val["rows"]}):
        p = ROOT / "runs/v10_batches" / b / "batch_summary.json"
        if p.exists():
            (STAGE / "reports" / f"batch_summary_{b}.json").write_text(
                p.read_text(encoding="utf-8"), encoding="utf-8")

    with open(STAGE / "JFR_MANIFEST.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "batch", "file", "bytes", "path"])
        w.writerows(raw_rows)

    manifest = {
        "generated": "2026-12-14",
        "scenarios": len(val["rows"]),
        "stand_ok": val["full_ok"],
        "raw_excluded": {"app.jfr/app.retention.jfr/raw_samples.jsonl": True,
                         "reason": "size ~18 GiB; paths in JFR_MANIFEST.csv"},
        "success_and_pl": {
            "domain_aware": {"k": pl["k"], "n": pl["n"], "p_L": pl["p_L"],
                             "note": "includes UNCERTAIN channels; optimistic"},
            "strict_valid": pl["strict_valid"],
            "domain_uncertain": pl["domain_uncertain"],
            "H_heap_only": pl["heap_only"],
            "heap_domain": pl["heap_domain"],
            "original_6": pl["original_6"],
        },
        "docs": DOCS,
        "code": CODE,
    }
    (STAGE / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    readme = f"""# leak.zip — успешные эксперименты v10

84/84 leak-сценариев и 100/100 benign-сценариев Stage 1 прогнаны в профиле
512m/1800s+620s; все OK (нет OOM, G1=VALID). Это гарантия **стенда**, не TPR.

## Результаты
- heap-домен, исходная версия: **14/57**, p_L=0.1550.
- heap-домен, доработанная версия, кластерный порог **0.26**: **50/57**
  (описательный replay).
- benign FPR: **2/100**, p_U=0.0616; FP: BENIGN_012 и BENIGN_058.
- Новый контрольный пакет NEWTESTS (10 сценариев, 1 параллельный батч):
  **TP=4, FP=1, TN=4, FN=1** — 2 ошибки из 10. FP: NT_BENIGN_FILL
  (S_ref=0.7965, bounded fill+плато); FN: NT_LEAK_SLOW (S_ref=0.2038,
  медленная утечка). TPR=0.80, FPR=0.20; p_L(4/5)=0.3426, p_U(1/5)=0.6574.
  Описательно вместе со старым корпусом: benign FP 3/105 (p_U=0.0722),
  heap 54/62 (p_L=0.7792).
- 049/096 — `MARGINAL`/`would_be_positive`, не positive.
- Исходные 6 сценариев — исторический подкорпус, не основной результат.

p_L/p_U — точные границы Клоппера–Пирсона; они характеризуют данный
корпус и фиксированный критерий успеха.

## Версия детектора
Сохранённые 84 `result.json` — `detectorVersion=stage1-1.0`,
`CALIBRATION_SKIPPED`, F0. Доработанная версия доступна за `g1Mode=V10A`
(`G1V10A`, `b_H*tDurFix`, `tObsValidMin=1200`, `tTrigger=0.26`).
Replay: 14/57 → **50/57**; benign: 2/100 → 2/100. Новые тесты —
`newtests/` (10 сценариев, 8/10 верных; 2 ошибки — NT_BENIGN_FILL FP и
NT_LEAK_SLOW FN). Это контрольный пакет, а не внешняя независимая
leak-валидация; см. `reports/V10A-REPLAY.md` и
`reports/BENIGN-VALIDATION.md`.

## Структура
- experiments/<scenario>/ — result.json, bundle.json, metadata/info, логи;
  RUN_SOURCE.txt указывает на исходные JFR (не включены: ~18 GiB).
- docs/ — Final4, STAND-GUARANTEE, STAND-VALIDATION, LEAK-SUCCESS-PL,
  POSSIBLE-SLOWLY-LEAK-IMPLEMENTATION, JMC/v10-документы, EXPERIMENT-4/5.docx,
  EXPERIMENT-PRE-FINAL.docx.
- code/ — полный исходный код (`java/src/lab/detector`, `appkit`, `apps`),
  скрипты, tools, catalog; пути сохранены.
- reports/ — сводки, p_L, batch_summary, REVIEW-AUDIT, V10A-REPLAY,
  V10A-AUDIT, BENIGN-VALIDATION.
- JFR_MANIFEST.csv — пути/размеры исключённых JFR.
"""
    (STAGE / "README.md").write_text(readme, encoding="utf-8")

    if ZIP.exists():
        ZIP.unlink()
    # deterministic-ish zip; deflate JSON well
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in STAGE.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(STAGE).as_posix())
    size = ZIP.stat().st_size
    print(f"scenarios copied: {copied}")
    print(f"zip: {ZIP}  {size/1024/1024:.1f} MiB")
    print(f"raw excluded entries: {len(raw_rows)}")


if __name__ == "__main__":
    main()
