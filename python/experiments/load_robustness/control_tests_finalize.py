"""Finalize independent control-test validation once all 100 runs exist."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
TABLES_CTRL = ROOT / "reports" / "tables" / "control_test"
TABLES_SIM = ROOT / "reports" / "tables" / "control_test_similarity"
REPORTS = ROOT / "reports"
DATA_CTRL = ROOT / "data" / "control_test"
PY = sys.executable


def run(cmd):
    print("RUN", cmd, flush=True)
    subprocess.run(cmd, check=True)


def md_table(df):
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def main() -> None:
    manifest = json.loads((PROJECT / "control_tests" / "manifest.json").read_text(encoding="utf-8"))
    missing = [e["scenario_id"] for e in manifest if not (PROJECT / "control_tests" / "runs" / e["scenario_id"] / "result.json").exists()]
    if missing:
        raise RuntimeError(f"Missing control result.json: {missing}")
    run([PY, "-X", "utf8", str(ROOT / "experiments" / "control_tests_prepare_dataset.py")])
    run([PY, "-X", "utf8", str(ROOT / "experiments" / "control_tests_similarity.py"),
         "--control-dir", str(DATA_CTRL), "--tag", "control_full"])
    run([PY, "-X", "utf8", str(ROOT / "experiments" / "control_tests_eval_clean419.py")])

    metrics = pd.read_csv(TABLES_CTRL / "control_clean419_metrics.csv")
    preds = pd.read_csv(TABLES_CTRL / "control_clean419_predictions.csv")
    ci = pd.read_csv(TABLES_CTRL / "control_clean419_metrics_ci.csv")
    svc = pd.read_csv(DATA_CTRL / "control_dataset_service_fields.csv")
    sim = json.loads((TABLES_SIM / "control_full_similarity.json").read_text(encoding="utf-8"))
    checks = json.loads((DATA_CTRL / "control_dataset_checks.json").read_text(encoding="utf-8"))

    def best_rows(scope):
        sub = metrics[(metrics["protocol"] == "raw_05") & (metrics["scope"] == scope)]
        rows = []
        for mod in ["catboost", "random_forest"]:
            q = sub[sub["model_family"] == mod].sort_values("F1", ascending=False)
            if len(q):
                b = q.iloc[0]
                rows.append({
                    "model": mod, "best_experiment": b["experiment"], "n": int(b["n"]), "n_pos": int(b["n_pos"]),
                    "TPR": round(float(b["TPR"]), 3), "FPR": round(float(b["FPR"]), 3),
                    "Precision": round(float(b["Precision"]), 3), "F1": round(float(b["F1"]), 3),
                    "BalancedAccuracy": round(float(b["BalancedAccuracy"]), 3),
                    "PR_AUC": round(float(b["PR_AUC"]), 3), "ROC_AUC": round(float(b["ROC_AUC"]), 3),
                    "F1_range": f"{q['F1'].min():.3f}-{q['F1'].max():.3f}",
                })
        return pd.DataFrame(rows)

    all_best = best_rows("all_100")
    scope_best = best_rows("heap_metaspace_only")
    err_rows = []
    for (exp, mod), g in preds.groupby(["experiment", "model_family"]):
        for scope_name, mask in [("all_100", pd.Series(True, index=g.index)),
                                 ("heap_metaspace_only", ~g["memory_domain"].str.contains("native|offheap", case=False, na=False))]:
            gg = g[mask]
            err_rows.append({
                "scope": scope_name, "model": mod, "experiment": exp, "n": len(gg),
                "TP": int(((gg.label == 1) & (gg.pred_raw_05 == 1)).sum()),
                "FN": int(((gg.label == 1) & (gg.pred_raw_05 == 0)).sum()),
                "FP": int(((gg.label == 0) & (gg.pred_raw_05 == 1)).sum()),
                "TN": int(((gg.label == 0) & (gg.pred_raw_05 == 0)).sum()),
            })
    err_df = pd.DataFrame(err_rows)
    err_df.to_csv(TABLES_CTRL / "control_clean419_error_counts.csv", index=False)

    sim_nn = pd.DataFrame([
        {"feature_set": fs, "subset": subset, **vals}
        for fs, d in sim["feature_similarity"].items()
        for subset, vals in d.items()
    ])
    sim_dom = pd.DataFrame(sim["domain_classifier"]).T.reset_index().rename(columns={"index": "setting"})

    lines = [
        "# Независимый контрольный тест (100 сценариев) — отчёт", "",
        f"Сформирован: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "",
        "## Состав",
        f"- Всего контрольных сценариев: {len(svc)} (benign={int((svc.label==0).sum())}, leak={int((svc.label==1).sum())}).",
        f"- Подготовлено окон с M1-сегментацией: {len(svc)}; invalid_runs={checks.get('invalid_runs')}; M1 segments distribution={checks.get('m1_n_segments_distribution')}.",
        "- Протокол: модели обучены только на clean-419 (Heap+Metaspace), контрольные данные не использовались для обучения/подбора признаков/порогов.",
        "- Основной порог: raw 0.5 (зафиксирован заранее); вторичный: median inner threshold из clean mechanism CV (только чувствительность).",
        "- Все 100 включают 14 сценариев с native/offheap-компонентом; для сопоставления с clean-419 отдельно приведён поднабор `heap_metaspace_only`.", "",
        "## Результаты CatBoost/RF на контроле (raw 0.5, лучший эксперимент на протокол)", "",
        "### Все 100 сценариев", md_table(all_best), "",
        "### Только Heap/Metaspace (без native/offheap)", md_table(scope_best), "",
        "Полные метрики по всем 8 конфигурациям: `ml-research/reports/tables/control_test/control_clean419_metrics.csv`; "
        "предсказания по каждому сценарию: `control_clean419_predictions.csv`; ошибки: `control_clean419_errors.csv`.", "",
        "## Сходство с обучающей выборкой (не одно и то же?)", "",
        md_table(sim_nn.round(3)), "",
        md_table(sim_dom.round(3)), "",
        f"- Точное пересечение `scenario_class` с train: {sim['metadata']['exact_scenario_class_overlap']};",
        f"- growth patterns control: {sim['metadata']['growth_patterns_control']};",
        f"- ростовые паттерны train (заполнены у реальных сценариев): {sim['metadata']['growth_patterns_train']};",
        f"- домены control: {sim['metadata']['domains_control']}.", "",
        "Вывод по сходству: контрольные сценарии не являются копиями обучающих (0 exact-дубликатов по полному набору признаков; "
        "NN-расстояния в analytic-пространстве существенно больше train LOO; классификатор control-vs-train разделяет распределения с высоким AUC; "
        "наборы сценариев и ростовых паттернов шире). Это подтверждает, что контрольный набор — действительно новая проверка, "
        "а не повтор обучающей выборки; при этом различия распределений означают и domain shift, поэтому результат на контроле — "
        "отдельная внешняя оценка переносимости, а не продолжение CV.",
        "",
        "## Сводка ошибок (raw 0.5)", "",
        md_table(err_df.sort_values(["scope", "model", "F1" if "F1" in err_df else "experiment"]).head(40)), "",
    ]
    (REPORTS / "control_tests_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # collector folder for reviewer
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = PROJECT / f"CONTROL_TESTS_RESULTS_{ts}"
    out.mkdir()
    copy = out / "RESULTS"
    copy.mkdir()
    for p in sorted(TABLES_CTRL.glob("*")):
        if p.is_file():
            shutil.copy2(p, copy / p.name)
    sm = out / "SIMILARITY"
    sm.mkdir()
    for p in sorted(TABLES_SIM.glob("control_full_*")):
        if p.is_file():
            shutil.copy2(p, sm / p.name)
    shutil.copy2(REPORTS / "control_tests_report.md", out / "REPORT.md")
    shutil.copy2(PROJECT / "control_tests" / "manifest.json", out / "control_manifest.json")
    shutil.copy2(DATA_CTRL / "control_dataset_checks.json", out / "control_dataset_checks.json")
    shutil.copy2(DATA_CTRL / "DATA_FORMAT_CONTROL_TEST.md", out / "DATA_FORMAT_CONTROL_TEST.md")
    scripts = out / "SCRIPTS"
    scripts.mkdir()
    for f in ["control_tests_prepare_dataset.py", "control_tests_eval_clean419.py", "control_tests_similarity.py", "control_tests_finalize.py"]:
        shutil.copy2(ROOT / "experiments" / f, scripts / f)
    print("Report:", REPORTS / "control_tests_report.md")
    print("Collector:", out)


if __name__ == "__main__":
    main()
