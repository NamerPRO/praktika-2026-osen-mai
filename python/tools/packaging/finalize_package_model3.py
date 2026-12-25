# -*- coding: utf-8 -*-
"""Finalize CANDIDATE_FINAL_MODEL_3: provenance, environment, manifest, checksums.

Author: Avdiyants Petr Stanislavovich, group M8O-206SV-25.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

PKG = Path(__file__).resolve().parents[2]
WORKSPACE = PKG.parent
PKG1 = WORKSPACE / "CANDIDATE_FINAL_MODEL_1"
BATCH_ROOT = PKG1 / "repro" / "proof" / "runs" / "v10_batches"
AUTHOR = "Авдиянц Петр Станиславович, группа М8О-206СВ-25"
RELEASE = "CANDIDATE_FINAL_MODEL_3"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_stats(path: Path):
    files = [p for p in path.rglob("*") if p.is_file()]
    return len(files), int(sum(p.stat().st_size for p in files))


def find_original_batches():
    for cand in [WORKSPACE.parent]:
        if cand.exists():
            for d in cand.iterdir():
                if d.is_dir() and (d / "runs" / "v10_batches").exists():
                    return d / "runs" / "v10_batches"
    return None


def build_provenance():
    prov = PKG / "provenance"
    prov.mkdir(parents=True, exist_ok=True)
    original = find_original_batches()
    sources = [
        ("loadmatched150", BATCH_ROOT, "col_absth_loadmatched_20261222_w", PKG / "data/training/service_fields_loadmatched150.csv"),
        ("extended150", BATCH_ROOT, "col_absth_ext_20261223_w", PKG / "data/training/service_fields_extended150.csv"),
        ("old228", BATCH_ROOT, "col_20261220_full_w", PKG / "data/evaluation/service_fields_old228.csv"),
        ("reverse90", BATCH_ROOT, "col_absth_rev_20261222_w", PKG / "data/evaluation/service_fields_reverse90.csv"),
        ("absth90", BATCH_ROOT, "col_absth_20261221_w", PKG / "data/evaluation/service_fields_absth90.csv"),
        ("controlling_stake_new", original, "col_controlling_stake_20261221", PKG / "data/evaluation/service_fields_controlling_stake_new.csv"),
        ("controlling_stake_legacy", original, "controlling-stake", PKG / "data/evaluation/service_fields_controlling_stake_legacy.csv"),
    ]
    rows = []
    for corpus, root, prefix, svc_path in sources:
        if root is None or not root.exists():
            raise FileNotFoundError((corpus, root))
        svc = pd.read_csv(svc_path).set_index("sample_id")
        found = {}
        for wave in sorted(root.iterdir()):
            if not wave.is_dir() or not wave.name.startswith(prefix):
                continue
            if corpus == "controlling_stake_legacy" and wave.name.startswith("col_"):
                continue
            for rd in sorted(p for p in wave.iterdir() if p.is_dir()):
                if not (rd / "bundle.json").exists():
                    continue
                info_p = rd / "info.json"
                sid = ""
                if info_p.exists():
                    try:
                        info = json.loads(info_p.read_text(encoding="utf-8"))
                        sid = str((info.get("scenario") or {}).get("scenario_id") or "")
                    except Exception:
                        sid = ""
                if sid:
                    found[sid] = (wave.name, rd)
        expected = set(svc.index.astype(str))
        if set(found) != expected:
            raise AssertionError((corpus, len(found), len(expected), list(expected - set(found))[:3], list(set(found) - expected)[:3]))
        for sid in svc.index.astype(str):
            wave, rd = found[sid]
            n_files, n_bytes = tree_stats(rd)
            m = svc.loc[sid]
            try:
                rel = rd.relative_to(WORKSPACE).as_posix()
            except ValueError:
                rel = str(rd)
            rows.append({
                "corpus": corpus,
                "wave": wave,
                "run_dir_name": rd.name,
                "scenario_id": sid,
                "label": int(m["label"]) if "label" in m else None,
                "group": str(m.get("group", m.get("scenario_class", ""))),
                "domain": str(m.get("domain", "")),
                "load_band": str(m.get("load_band", "")),
                "file_count": n_files,
                "size_bytes": n_bytes,
                "source_path": rel,
            })
    df = pd.DataFrame(rows)
    df.to_csv(prov / "raw_runs_manifest.csv", index=False)
    summary = {
        "author": AUTHOR,
        "release": RELEASE,
        "n_runs": int(len(df)),
        "n_files": int(df.file_count.sum()),
        "size_bytes": int(df.size_bytes.sum()),
        "by_corpus": {
            c: {"runs": int(len(g)), "files": int(g.file_count.sum()), "size_bytes": int(g.size_bytes.sum())}
            for c, g in df.groupby("corpus")
        },
        "note": "raw JFR runs remain in CANDIDATE_FINAL_MODEL_1/repro/proof/runs/v10_batches and in the source evidence directory; package stores features and manifests",
    }
    (prov / "raw_runs_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return df, summary


def main():
    t0 = time.perf_counter()
    prov = PKG / "provenance"
    prov.mkdir(parents=True, exist_ok=True)

    # combined model metadata
    per_model = []
    for d in sorted((PKG / "models").iterdir()):
        if d.is_dir() and (d / "model_metadata.json").exists():
            per_model.append(json.loads((d / "model_metadata.json").read_text(encoding="utf-8")))
    (PKG / "config" / "model_metadata.json").write_text(
        json.dumps({"author": AUTHOR, "release": RELEASE, "models": per_model}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # provenance raw runs
    raw_df, raw_summary = build_provenance()

    # data/config/model/result hashes
    data_hashes = {}
    for sub in ["data/training", "data/evaluation", "config", "models", "results/tables"]:
        for p in sorted((PKG / sub).rglob("*")):
            if p.is_file():
                data_hashes[p.relative_to(PKG).as_posix()] = {
                    "sha256": sha256_file(p), "size_bytes": p.stat().st_size
                }
    (prov / "data_hashes.json").write_text(json.dumps({
        "author": AUTHOR, "release": RELEASE, "files": data_hashes
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # environment
    versions = {}
    for name in ["numpy", "pandas", "scipy", "sklearn", "catboost", "xgboost", "joblib", "docx"]:
        try:
            mod = __import__(name)
            versions[name] = getattr(mod, "__version__", "unknown")
        except Exception as e:
            versions[name] = f"unavailable: {e}"
    env = {
        "release": RELEASE,
        "author": AUTHOR,
        "captured_local": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "os": platform.platform(),
        "python": sys.version,
        "versions": versions,
    }
    (PKG / "environment.json").write_text(json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")

    # requirements lock from pip freeze
    try:
        freeze = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True, encoding="utf-8", errors="replace")
        lines = sorted({ln.strip() for ln in freeze.splitlines() if ln.strip() and not ln.startswith("-e ")})
        (PKG / "requirements-lock.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception as e:
        (PKG / "requirements-lock.txt").write_text(f"# pip freeze unavailable: {e}\n", encoding="utf-8")

    # verify_checksums.py
    verify_src = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify CHECKSUMS_SHA256.txt for CANDIDATE_FINAL_MODEL_3."""
from __future__ import annotations

import argparse
import hashlib
import sys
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
        print("missing", ck)
        return 2
    checked = 0
    bad = []
    for line in ck.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, rel = line.split(None, 1)
        rel = rel.strip().lstrip("*")
        p = root / rel
        if not p.exists():
            bad.append((rel, "missing"))
            continue
        actual = sha256(p)
        checked += 1
        if actual != digest:
            bad.append((rel, f"hash {actual[:16]} != {digest[:16]}"))
    print(f"checked={checked} mismatches={len(bad)}")
    for rel, why in bad[:50]:
        print("BAD", rel, why)
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main())
'''
    (PKG / "verify_checksums.py").write_text(verify_src, encoding="utf-8")

    # checksums
    exclude = {"CHECKSUMS_SHA256.txt", "MANIFEST.json"}
    files = sorted([p for p in PKG.rglob("*") if p.is_file() and p.relative_to(PKG).as_posix() not in exclude],
                   key=lambda p: p.relative_to(PKG).as_posix())
    lines, entries = [], []
    for p in files:
        rel = p.relative_to(PKG).as_posix()
        d = sha256_file(p)
        lines.append(f"{d}  {rel}")
        entries.append({"path": rel, "sha256": d, "bytes": p.stat().st_size})
    (PKG / "CHECKSUMS_SHA256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # manifest
    meta = json.loads((PKG / "config" / "model_metadata.json").read_text(encoding="utf-8"))
    ext_df = pd.read_csv(PKG / "results/tables/metrics_external_all.csv")
    oof_df = pd.read_csv(PKG / "results/tables/metrics_oof_train300.csv")
    models_manifest = []
    for m in meta["models"]:
        folder = PKG / "models" / m["folder"]
        comps = []
        for fn in m["components"]:
            fp = folder / fn
            comps.append({"file": fn, "sha256": sha256_file(fp), "bytes": fp.stat().st_size})
        models_manifest.append({
            "model_id": m["model_id"], "folder": f"models/{m['folder']}",
            "components": comps, "weights": m["weights"], "threshold": m["threshold"],
            "n_features": m["n_features"], "file": f"models/{m['folder']}/{m['components'][0]}",
            "sha256": comps[0]["sha256"], "size_bytes": comps[0]["bytes"],
        })
    external_summary = {}
    for mid in [m["model_id"] for m in meta["models"]]:
        sub = ext_df[ext_df.model_id == mid]
        external_summary[mid] = {
            r.test: {"F1": float(r.F1), "ROC_AUC": float(r.ROC_AUC), "TP": int(r.TP), "FP": int(r.FP),
                     "TN": int(r.TN), "FN": int(r.FN)}
            for _, r in sub.iterrows()
        }
    oof_summary = {}
    for mid in [m["model_id"] for m in meta["models"]]:
        sub = oof_df[(oof_df.model_id == mid) & (oof_df["split"] == "train300_oof")]
        if len(sub):
            r = sub.iloc[0]
            oof_summary[mid] = {"F1": float(r.F1), "ROC_AUC": float(r.ROC_AUC),
                                "PR_AUC": float(r.PR_AUC), "Accuracy": float(r.Accuracy),
                                "Brier": float(r.Brier)}
    manifest = {
        "package": "CANDIDATE_FINAL_MODEL_3",
        "release": "CANDIDATE_FINAL_MODEL_3",
        "author": AUTHOR,
        "date": "2026-12-25",
        "model_family": "HEAPHERO-12: LogReg and 50/50 LogReg+XGBoost, LogReg+RandomForest, LogReg+CatBoost",
        "training": {"loadmatched150": 150, "extended150": 150, "train300": 300, "leak": 150, "benign": 150},
        "features": {"n_features": 12, "core10": 10, "analogy2": 2,
                     "columns_file": "config/feature_columns.json",
                     "formulas_file": "config/feature_formulas.json"},
        "models": models_manifest,
        "protocol": {
            "threshold": 0.5, "cv": "StratifiedKFold(5, shuffle=True, random_state=2026)",
            "test_tuning": False, "bootstrap_resamples": 1000,
            "external_tests": ["old228_all", "old75", "old75_clean", "old153_all", "old153_clean",
                               "reverse90", "ABSTH90", "ABSTH30", "controlling_stake_new",
                               "controlling_stake_legacy"],
        },
        "metrics_extended_selected": external_summary,
        "metrics_oof_train300": oof_summary,
        "raw_runs": raw_summary,
        "documentation": {
            "readme": "README.md", "model_card": "MODEL_CARD.md", "data_card": "DATA_CARD.md",
            "training_process": "TRAINING_PROCESS.md", "evaluation": "EVALUATION_AND_LOAD.md",
            "features": "FEATURES.md", "reproduction": "REPRODUCTION.md",
            "report_docx": next(iter((PKG / "docs").glob("*.docx"))).name,
            "report_markdown": "docs/20261225-HEAPHERO-COMPACT-MODELS.md",
            "blog_catalog": "docs/heaphero_blog_catalog.csv",
        },
        "checksums": {
            "file": "CHECKSUMS_SHA256.txt", "algorithm": "SHA-256",
            "n_files": len(files), "total_bytes": int(sum(e["bytes"] for e in entries)),
            "excludes": ["CHECKSUMS_SHA256.txt", "MANIFEST.json"],
        },
        "top_level_entries": sorted([p.name + ("/" if p.is_dir() else "") for p in PKG.iterdir()]),
    }
    (PKG / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("finalized", PKG, "files", len(files), "bytes", manifest["checksums"]["total_bytes"],
          "raw_runs", raw_summary["n_runs"], "elapsed", round(time.perf_counter() - t0, 1))


if __name__ == "__main__":
    main()
