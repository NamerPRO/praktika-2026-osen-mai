# -*- coding: utf-8 -*-
"""Validate completed extended corpus (all 150) and build 336-feature table."""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
PACKAGE = WORKSPACE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))
import process_loadmatched_20261222 as plm  # noqa: E402

BATCH_ROOT = PROOF / "runs" / "v10_batches"
MANIFEST = PROOF / "a_bullet_load_matched_extended_20261223" / "manifest.json"
WAVES_JSON = PROOF / "runs" / "collection_absth_ext_20261223" / "waves.json"
OUT = ROOT / "data" / "loadproof_v3_extended_all150_20261223"
OUT.mkdir(parents=True, exist_ok=True)
WAVES = [f"col_absth_ext_20261223_w{i:02d}" for i in range(1, 13)]


def main():
    t0 = time.perf_counter()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    specs = {str(s["scenario_id"]): s for s in manifest["scenarios"]}
    waves_doc = json.loads(WAVES_JSON.read_text(encoding="utf-8"))
    wave_specs = {w["name"]: list(w["scenario_ids"]) for w in waves_doc["waves"] if w["name"] in WAVES}
    expected = sum((wave_specs[w] for w in WAVES), [])
    assert len(expected) == 150 and len(set(expected)) == 150
    sel_doc = json.loads((PACKAGE / "config" / "selected_features.json").read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    assert len(selected) == 336

    records, svc_rows, invalid = [], [], []
    for wave in WAVES:
        wdir = BATCH_ROOT / wave
        expected_set = set(wave_specs[wave])
        seen = set()
        for run_dir in sorted([p for p in wdir.iterdir() if p.is_dir()]):
            bp, rp, ip = run_dir / "bundle.json", run_dir / "result.json", run_dir / "info.json"
            if not (bp.exists() and rp.exists() and ip.exists()):
                continue
            info = json.loads(ip.read_text(encoding="utf-8"))
            sc = info.get("scenario") or {}
            sid = str(sc.get("scenario_id") or "")
            assert sid in expected_set and sid not in seen, (wave, sid)
            seen.add(sid)
            ok, reasons, vm = plm.validate_one(run_dir)
            if not ok:
                invalid.append({"sample_id": sid, "wave": wave, "reasons": reasons})
            bundle = json.loads(bp.read_text(encoding="utf-8"))
            result = json.loads(rp.read_text(encoding="utf-8"))
            spec = specs[sid]
            feats = plm.compute_features_for_spec(spec, run_dir)
            records.append({"sample_id": sid, "features": feats})
            svc_rows.append({
                "sample_id": sid, "scenario_id": sid, "wave": wave, "wave_num": int(wave[-2:]),
                "class": spec.get("class"), "fqcn": spec.get("fqcn"), "group": spec.get("group"),
                "label": int(spec["label"]), "label_name": spec.get("label_name"),
                "scenario_type": spec.get("scenario_type"), "domain": spec.get("domain"),
                "expected_memory_domain": spec.get("expected_memory_domain"),
                "load_band": spec.get("load_band"), "variant": spec.get("variant"),
                "scenario_class": spec.get("scenario_class"), "profile": spec.get("profile"),
                "peak_heap_mib": vm.get("peak_heap_mib"), "duration_sec": vm.get("durationSec"),
                "request_errors": vm.get("request_errors"), "oom": vm.get("oom"),
                "safety_stop": vm.get("safety_stop"), "settings": vm.get("schemaVersion"),
                "globalStatus": (result.get("dataQuality") or {}).get("globalStatus"),
                "g1_status": ((result.get("channels") or {}).get("G1") or {}).get("status"),
                "g1_series": ((result.get("channels") or {}).get("G1") or {}).get("seriesType"),
                "threadSupport": json.dumps(bundle.get("threadSupport"), sort_keys=True),
                "n_threads_samples": len(bundle.get("threads") or []),
                "collectionErrors": json.dumps(bundle.get("collectionErrors") or []),
            })
        assert seen == expected_set, (wave, len(seen), len(expected_set))
    assert len(records) == 150, len(records)
    svc = pd.DataFrame(svc_rows)
    assert svc["sample_id"].is_unique
    X = pd.DataFrame([{c: r["features"].get(c, np.nan) for c in selected} | {"sample_id": r["sample_id"]} for r in records])
    for c in selected:
        X[c] = pd.to_numeric(X[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    X = X.set_index("sample_id").loc[svc["sample_id"]].reset_index()
    assert list(X.columns) == ["sample_id"] + selected
    X.to_csv(OUT / "features_extended_all150.csv.gz", index=False, compression="gzip")
    svc.to_csv(OUT / "service_fields_extended_all150.csv", index=False)
    nan_counts = X[selected].isna().sum()
    val = {
        "corpus": "a_bullet_load_matched_extended_20261223",
        "n_expected": 150, "n_found": len(records), "n_invalid": len(invalid), "invalid": invalid,
        "schemaVersion_counts": svc["settings"].astype(str).value_counts().to_dict(),
        "globalStatus_counts": svc["globalStatus"].astype(str).value_counts().to_dict(),
        "g1_status_counts": svc["g1_status"].astype(str).value_counts().to_dict(),
        "label_counts": svc["label_name"].value_counts().to_dict(),
        "scenario_type_counts": svc["scenario_type"].value_counts().to_dict(),
        "group_counts": svc["group"].value_counts().to_dict(),
        "domain_counts": svc["domain"].value_counts().to_dict(),
        "load_band_counts": svc["load_band"].value_counts().to_dict(),
        "request_errors_nonzero": int((pd.to_numeric(svc["request_errors"], errors="coerce").fillna(0) != 0).sum()),
        "oom_count": int(svc["oom"].astype(bool).sum()),
        "safety_stop_count": int(svc["safety_stop"].astype(bool).sum()),
        "threads_samples_min_max": [int(svc["n_threads_samples"].min()), int(svc["n_threads_samples"].max())],
        "threadSupport_all_true_count": int((svc["threadSupport"] == json.dumps({"deadlockDetection": True, "threadAllocatedBytes": True, "threadContention": True, "threadCpuTime": True, "threadMxBean": True}, sort_keys=True)).sum()),
        "feature_nan_fraction": float(X[selected].isna().to_numpy().mean()),
        "rows_with_any_nan": int(X[selected].isna().any(axis=1).sum()),
        "nan_features": nan_counts[nan_counts > 0].to_dict(),
        "batch_ok_counts_from_summaries": {
            w: json.loads((BATCH_ROOT / w / "batch_summary.json").read_text(encoding="utf-8")).get("ok_count")
            for w in WAVES if (BATCH_ROOT / w / "batch_summary.json").exists()
        },
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (OUT / "validation.json").write_text(json.dumps(val, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(val, ensure_ascii=False, indent=2))
    print("saved", OUT, flush=True)


if __name__ == "__main__":
    main()
