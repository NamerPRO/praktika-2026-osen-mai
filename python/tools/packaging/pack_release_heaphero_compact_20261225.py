# -*- coding: utf-8 -*-
"""Package corrected compact HEAPHERO release (HEAPHERO_MODEL_20261225)."""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ML = ROOT / "ml-research"
DATA = ML / "data" / "heaphero_compact_20261225"
MODELS_SRC = ML / "models" / "heaphero_compact_20261225"
TBL_SRC = ML / "reports" / "tables" / "heaphero_compact_20261225"
EXP = ML / "experiments"
PKG = ROOT / "HEAPHERO_MODEL_20261225"

for sub in ["models", "data", "config", "results/tables", "scripts", "docs"]:
    (PKG / sub).mkdir(parents=True, exist_ok=True)

# copy models
for rel in ["HH10", "HH12"]:
    (PKG / "models" / rel).mkdir(parents=True, exist_ok=True)
    for p in sorted((MODELS_SRC / rel).glob("*")):
        if p.is_file():
            shutil.copy2(p, PKG / "models" / rel / p.name)
shutil.copy2(MODELS_SRC / "model_metadata.json", PKG / "models" / "model_metadata.json")

# copy data/results
for p in sorted(DATA.iterdir()):
    if p.is_file():
        shutil.copy2(p, PKG / "data" / p.name)
for p in sorted(TBL_SRC.iterdir()):
    if p.is_file():
        shutil.copy2(p, PKG / "results" / "tables" / p.name)

# copy scripts (archival)
for name in [
    "heaphero_compact_features_20261225.py",
    "heaphero_compact_train_eval_20261225.py",
    "heaphero_linear_fix_diagnostic_20261225.py",
    "build_heaphero_compact_doc_20261225.py",
    "pack_release_heaphero_compact_20261225.py",
]:
    shutil.copy2(EXP / name, PKG / "scripts" / name)

# copy feature columns config
shutil.copy2(DATA / "feature_columns.json", PKG / "config" / "feature_columns.json")

# training manifest
fcols = json.loads((DATA / "feature_columns.json").read_text(encoding="utf-8"))
val = json.loads((DATA / "extraction_validation.json").read_text(encoding="utf-8"))
metas = {c: pd.read_csv(DATA / f"service_fields_{c}.csv") for c in
         ["loadmatched150", "extended150", "old228", "reverse90", "absth90",
          "controlling_stake_new", "controlling_stake_legacy"]}
train_manifest = {
    "release": "HEAPHERO_COMPACT_20261225",
    "feature_family": "Compact HeapHero-inspired: 10 article signals + 2 non-heap analogies",
    "n_features_core10": 10,
    "n_features_total12": 12,
    "feature_columns_file": "config/feature_columns.json",
    "core10": fcols["core10"],
    "analogy2": fcols["analogy2"],
    "train": {
        "corpora": ["a_bullet_load_matched_train_20261222 (150)", "a_bullet_load_matched_extended_20261223 (150)"],
        "n": 300, "n_leak": 150, "n_benign": 150,
        "composition": {
            "loadmatched150": {"n": 150, "leak": 75, "benign": 75, "waves": "col_absth_loadmatched_20261222_w01..w12"},
            "extended150": {"n": 150, "leak": 75, "benign": 75, "waves": "col_absth_ext_20261223_w01..w12",
                            "groups": metas["extended150"].query("corpus == 'extended150'")["label"].value_counts().to_dict()
                            if "corpus" in metas["extended150"].columns else {}},
        },
        "train_ids_list_in_data": True,
    },
    "validation": "StratifiedKFold(5, shuffle=True, random_state=2026) OOF only on train300",
    "external_tests": {
        "old228_all": 228, "old75": 75, "old75_clean": 59, "old153_all": 153, "old153_clean": 109,
        "reverse90": 90, "ABSTH90": 90, "ABSTH30": 30,
        "controlling_stake_new": 50, "controlling_stake_legacy": 50,
    },
    "protocol": {
        "threshold": 0.5, "tuned_on_external": False,
        "features_exclude": ["load descriptors", "scenario metadata", "stateStats/mechanism fields", "sample ids"],
        "source_raw": "CANDIDATE_FINAL_MODEL_1/repro/proof/runs/v10_batches + original evidence dir for controlling_stake raw bundles",
        "external_tests_disjoint_from_train": True,
    },
    "model_ids": sorted(json.loads((MODELS_SRC / "model_metadata.json").read_text(encoding="utf-8")).keys()),
    "note": "Corrected release: replaces 90-feature 20261224 package; tests now on all remaining corpora, not on extended150.",
}
(PKG / "config" / "training_manifest.json").write_text(json.dumps(train_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

# environment
pkgs = {}
for p in ["numpy", "pandas", "scipy", "scikit-learn", "catboost", "xgboost", "joblib"]:
    try:
        m = __import__(p.replace("-", "_"))
        pkgs[p] = getattr(m, "__version__", "unknown")
    except Exception as e:
        pkgs[p] = f"unavailable: {e}"
env = {"release": "HEAPHERO_COMPACT_20261225", "python": sys.version.split()[0],
       "platform": platform.platform(), "packages": pkgs}
(PKG / "environment.json").write_text(json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")

# README
readme = """# HEAPHERO_MODEL_20261225 — исправленный компактный релиз

> Заменяет ошибочный 90-признаковый пакет `HEAPHERO_MODEL_20261224` (был переобучен и тестировался не на тех корпусах).

## Что внутри

- **12 признаков:** 10 смысловых сигналов из статей HeapHero + 2 аналогии для non-heap зон (metaspace, native/offheap residual). Подробные формулы, обоснование и таблицы — в **[HEAPHERO.md](HEAPHERO.md)**.
- **Обучение:** 300 сценариев = loadmatched training 150 + extended150 (150 leak / 150 benign). Порог 0.5, без подбора на внешних тестах.
- **Модели:** CatBoost, RandomForest, XGBoost; обучены для HH12 (12 признаков) и HH10 (абляция: только 10 статейных признаков).
- **Внешние тесты:** old228 (228), old75 (75), old75_clean (59), old153 (153/109), reverse90 (90), ABSTH90 (90), ABSTH30 (30), controlling_stake new/legacy (50/50) — все метрики в `results/tables/metrics_external_all.csv`.

## Коротко о результате (HH12, порог 0.5)

| Тест | CatBoost F1 / ROC | RandomForest F1 / ROC | XGBoost F1 / ROC |
|---|---|---|---|
| train300 OOF | 0.890 / 0.955 | 0.883 / 0.947 | 0.856 / 0.948 |
| old228_all | 0.422 / 0.774 | 0.457 / 0.788 | 0.460 / 0.786 |
| reverse90 | 0.941 / 1.000 | 0.889 / 1.000 | 0.916 / 1.000 |
| ABSTH90 | 0.809 / 0.859 | 0.851 / 0.846 | 0.774 / 0.872 |
| controlling_stake_new | 0.000 / 0.750 | 0.000 / 0.730 | 0.214 / 0.617 |
| controlling_stake_legacy | 0.000 / 0.883 | 0.000 / 0.792 | 0.000 / 0.931 |

Ключевые выводы: 10 признаков статей без non-heap аналогий не работают (OOF F1 0.674–0.737); 12 работают на reverse90/ABSTH90 и на old228 для metaspace/native/offheap/threads, но плохо ловят old heap-утечки (2–3 из 66 TP) и имеют сдвиг калибровки на controlling-stake. Это Domain Shift, а не универсальный детектор.

## Структура

- `HEAPHERO.md` — полный отчёт: статьи, формулы 12 признаков, протокол, все таблицы, ограничения.
- `models/HH12/`, `models/HH10/`, `models/model_metadata.json`.
- `config/feature_columns.json`, `config/training_manifest.json`.
- `data/` — features/service_fields/diagnostics для train300 и внешних корпусов, `extraction_validation.json`.
- `results/tables/` — OOF, внешние тесты по всем корпусам, предсказания, важности, одномерные AUC, summary.
- `docs/heaphero_blog_catalog.csv` — 171 статья блога с категориями/пометками.
- `scripts/` — архивные копии скриптов эксперимента.
- `CHECKSUMS_SHA256.txt`, `verify_checksums.py`, `MANIFEST.json`.

## Проверка целостности

```powershell
cd HEAPHERO_MODEL_20261225
python verify_checksums.py
```
"""
(PKG / "README.md").write_text(readme, encoding="utf-8")

# verify script
verify_src = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify CHECKSUMS_SHA256.txt for HEAPHERO_MODEL_20261225."""
from __future__ import annotations
import argparse, hashlib, sys
from pathlib import Path

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    root = Path(args.root).resolve()
    ck = root / "CHECKSUMS_SHA256.txt"
    if not ck.exists():
        print("missing", ck); return 2
    checked, bad = 0, []
    for line in ck.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line: continue
        digest, rel = line.split(None, 1)
        rel = rel.strip().lstrip("*")
        p = root / rel
        if not p.exists():
            bad.append((rel, "missing")); continue
        actual = sha256(p); checked += 1
        if actual != digest:
            bad.append((rel, f"hash {actual[:16]} != {digest[:16]}"))
    print(f"checked={checked} mismatches={len(bad)}")
    for rel, why in bad[:50]: print("BAD", rel, why)
    return 0 if not bad else 2

if __name__ == "__main__":
    sys.exit(main())
'''
(PKG / "verify_checksums.py").write_text(verify_src, encoding="utf-8")

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

exclude = {"CHECKSUMS_SHA256.txt", "MANIFEST.json"}
files = sorted([p for p in PKG.rglob("*") if p.is_file() and p.relative_to(PKG).as_posix() not in exclude],
               key=lambda p: p.relative_to(PKG).as_posix())
lines, entries = [], []
for p in files:
    rel = p.relative_to(PKG).as_posix()
    d = sha256(p)
    lines.append(f"{d}  {rel}")
    entries.append({"path": rel, "sha256": d, "bytes": p.stat().st_size})
(PKG / "CHECKSUMS_SHA256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

metrics = pd.read_csv(TBL_SRC / "metrics_external_all.csv")
mark = {}
for fs in ["HH12", "HH10"]:
    mark[fs] = {}
    for model in ["catboost", "random_forest", "xgboost"]:
        sub = metrics[(metrics.feature_set == fs) & (metrics.model == model)]
        mark[fs][model] = {r.test: {"F1": float(r.F1), "ROC_AUC": float(r.ROC_AUC),
                                    "TPR": float(r.TPR), "FPR": float(r.FPR),
                                    "TP": int(r.TP), "FP": int(r.FP), "TN": int(r.TN), "FN": int(r.FN)}
                           for _, r in sub.iterrows()}
oof = pd.read_csv(TBL_SRC / "metrics_oof_train300.csv")
manifest = {
    "package": "HEAPHERO_MODEL_20261225",
    "release": "HEAPHERO_COMPACT_20261225",
    "date": "2026-12-25",
    "supersedes": "HEAPHERO_MODEL_20261224 (90-feature, overfit/wrong test protocol)",
    "document": "HEAPHERO.md",
    "n_features": {"HH12": 12, "HH10": 10},
    "models": [
        {"model_id": mid, "path": f"models/HH12/{mid}.{ext}",
         "sha256": sha256(PKG / f"models/HH12/{mid}.{ext}"),
         "bytes": (PKG / f"models/HH12/{mid}.{ext}").stat().st_size}
        for mid, ext in [("HEAPHERO_HH_CATBOOST__HH12", "cbm"), ("HEAPHERO_HH_RANDOM_FOREST__HH12", "joblib"),
                         ("HEAPHERO_HH_XGBOOST__HH12", "json")]
    ],
    "protocol": train_manifest["protocol"],
    "train": {"n": 300, "leak": 150, "benign": 150,
              "loadmatched150": 150, "extended150": 150},
    "external_tests": train_manifest["external_tests"],
    "metrics_hh12": mark["HH12"],
    "oof_hh12": {r.model + "|" + r.split: {"F1": float(r.F1), "ROC_AUC": float(r.ROC_AUC), "n": int(r.n)}
                 for _, r in oof[oof.feature_set == "HH12"].iterrows()},
    "checksums": {"file": "CHECKSUMS_SHA256.txt", "algorithm": "SHA-256",
                  "n_files": len(files), "total_bytes": int(sum(e["bytes"] for e in entries)),
                  "excludes": ["CHECKSUMS_SHA256.txt", "MANIFEST.json"]},
    "top_level_entries": sorted([p.name + ("/" if p.is_dir() else "") for p in PKG.iterdir()]),
}
(PKG / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print("packaged", PKG, "files", len(files), "bytes", manifest["checksums"]["total_bytes"])
print("models", [(m["model_id"], m["bytes"]) for m in manifest["models"]])
