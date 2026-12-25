"""Synthetic corpus (200 scenarios) + Proof Java programs + Attempt-2 segmentation.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/attempt2_synthetic_corpus.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ingestion import FIGURES_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from segmentation.attempt2 import DEFAULT_ATTEMPT2_CONFIG, segment_window_attempt2  # noqa: E402
from synthetic import generate_synthetic_corpus, scenarios_to_frames  # noqa: E402
from visualization import plot_attempt2_window  # noqa: E402

SYN_DATA = ensure_dir(ROOT / "data" / "synthetic")
PROOF = ensure_dir(ROOT / "Proof")
PROOF_JAVA = ensure_dir(PROOF / "java")
PROOF_CLASSES = ensure_dir(PROOF / "classes")
SYN_FIGS = ensure_dir(FIGURES_DIR / "phase2" / "segmentation" / "synthetic")
T2 = ensure_dir(TABLES_DIR / "attempt_2")


def write_proofs(scenarios) -> pd.DataFrame:
    for sc in scenarios:
        (PROOF_JAVA / f"{sc.sample_id}.java").write_text(sc.java_source, encoding="utf-8")
    sources_txt = PROOF / "sources.txt"
    sources_txt.write_text("\n".join(f"java/{sc.sample_id}.java" for sc in scenarios), encoding="utf-8")
    # compile all
    comp = subprocess.run(
        ["javac", "-encoding", "UTF-8", "-d", "classes", "@sources.txt"],
        cwd=PROOF, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if comp.returncode != 0:
        raise RuntimeError("javac failed: " + comp.stderr[:2000])
    rows = []
    for sc in scenarios:
        rr = subprocess.run(["java", "-cp", "classes", sc.sample_id], cwd=PROOF, capture_output=True, text=True, timeout=30)
        printed = []
        if rr.returncode == 0:
            for line in rr.stdout.strip().splitlines():
                parts = line.split()
                if len(parts) == 2:
                    printed.append(float(parts[1]))
        expected = [round(float(v), 3) for v in sc.true_y]
        got = [round(v, 3) for v in printed]
        max_err = float(np.max(np.abs(np.array(got) - np.array(expected)))) if len(got) == len(expected) and len(got) else float("nan")
        verified = bool(rr.returncode == 0 and len(got) == len(expected) and np.allclose(got, expected, atol=1e-9))
        rows.append(
            {
                "sample_id": sc.sample_id,
                "family": sc.family,
                "java_file": f"Proof/java/{sc.sample_id}.java",
                "compile_ok": True,
                "exit_code": int(rr.returncode),
                "n_points_printed": len(printed),
                "n_points_expected": len(expected),
                "max_abs_mismatch_rounded": max_err,
                "verified": verified,
                "stdout_first_5": ";".join(f"{v:.3f}" for v in got[:5]),
            }
        )
    ver = pd.DataFrame(rows)
    ver.to_csv(PROOF / "proof_verification_results.csv", index=False)
    summary = {
        "n_programs": int(len(ver)),
        "n_verified": int(ver["verified"].sum()),
        "all_verified": bool(ver["verified"].all()),
        "families": int(ver["family"].nunique()),
        "compilation": "javac 24, one command with @sources.txt into Proof/classes",
        "verification": "each program run with `java -cp classes <sample_id>`; printed retained MiB sequence compared to synthetic heap_true_mib (3 decimals)",
    }
    with open(PROOF / "proof_verification_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    return ver


def evaluate_segmentation(manifest, series, gt):
    seg_groups = {sid: df.sort_values("point_index") for sid, df in series.groupby("sample_id")}
    gt_groups = {sid: df.sort_values("gt_segment_index") for sid, df in gt.groupby("sample_id")}
    mby = manifest.set_index("sample_id")
    res_rows = []
    seg_rows = []
    eval_rows = []
    for idx, sid in enumerate(manifest["sample_id"]):
        df = seg_groups[sid]
        t_s = df["t_rel_s"].to_numpy(float)
        y = df["heap_mib"].to_numpy(float)
        ytrue = df["heap_true_mib"].to_numpy(float)
        segs, diag = segment_window_attempt2(t_s, y, float(mby.loc[sid, "window_duration_s"]), DEFAULT_ATTEMPT2_CONFIG)
        res_rows.append(
            {
                "sample_id": sid,
                "label": int(mby.loc[sid, "label"]),
                "label_name": mby.loc[sid, "label_name"],
                "family": mby.loc[sid, "family"],
                "n_points": len(y),
                "attempt2_n_segments": len(segs),
                "attempt2_segment_types": ";".join(s.segment_type for s in segs),
                "attempt2_slopes_json": json.dumps([round(s.slope_mib_per_min, 4) for s in segs]),
                "attempt2_sum_duration_norm": float(sum(s.duration_norm for s in segs)),
            }
        )
        for s in segs:
            seg_rows.append({"sample_id": sid, "family": mby.loc[sid, "family"], "label": int(mby.loc[sid, "label"]), **s.as_dict()})
        plot_attempt2_window(
            sample_id=sid, label_name=str(mby.loc[sid, "label_name"]), family=str(mby.loc[sid, "family"]),
            t_rel_s=t_s, heap_mib=y, segments=segs, output_path=SYN_FIGS / f"{sid}.png",
            config=DEFAULT_ATTEMPT2_CONFIG, subtitle="synthetic realistic scenario; dashed cyan = true trajectory (before observation noise)",
            show_ground_truth=ytrue,
        )
        # recovery metrics
        n = len(y)
        pred_lab = np.zeros(n, dtype=int)
        for k, sg in enumerate(segs):
            pred_lab[sg.start_idx:sg.end_idx] = k
        true_lab = np.zeros(n, dtype=int)
        g = gt_groups[sid]
        for k, (_, row) in enumerate(g.iterrows()):
            true_lab[int(row.start_idx):int(row.end_idx)] = k
        ari = float(adjusted_rand_score(true_lab, pred_lab))
        pred_bp = set(sg.end_idx for sg in segs[:-1])
        true_bp = set(int(v) for v in g["end_idx"].values[:-1])
        tp = sum(1 for b in pred_bp if any(abs(b - tb) <= 1 for tb in true_bp))
        prec = tp / len(pred_bp) if pred_bp else (1.0 if not true_bp else 0.0)
        rec = tp / len(true_bp) if true_bp else (1.0 if not pred_bp else 0.0)
        bf1 = 2 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0
        slope_errs = []
        for _, row in g.iterrows():
            if row["segment_type"] == "oscillation_plateau":
                continue
            best, bestov = None, 0
            a, b = int(row["start_idx"]), int(row["end_idx"])
            for sg in segs:
                ov = max(0, min(b, sg.end_idx) - max(a, sg.start_idx))
                if ov > bestov:
                    bestov, best = ov, sg
            if best is not None:
                slope_errs.append(abs(best.slope_mib_per_min - float(row["slope_mib_per_min"])))
        eval_rows.append(
            {
                "sample_id": sid,
                "family": mby.loc[sid, "family"],
                "label": int(mby.loc[sid, "label"]),
                "true_K": len(g),
                "pred_K": len(segs),
                "ARI": ari,
                "true_breakpoints": len(true_bp),
                "pred_breakpoints": len(pred_bp),
                "boundary_tp_pm1": tp,
                "boundary_f1_pm1": bf1,
                "mean_abs_slope_error": float(np.mean(slope_errs)) if slope_errs else float("nan"),
            }
        )
        if (idx + 1) % 25 == 0:
            print(f"  segmented synthetic {idx + 1}/{len(manifest)}")

    pd.DataFrame(res_rows).to_csv(SYN_DATA / "synthetic_segmentation_results.csv", index=False)
    pd.DataFrame(seg_rows).to_csv(SYN_DATA / "synthetic_segments.csv", index=False)
    ev = pd.DataFrame(eval_rows)
    ev.to_csv(SYN_DATA / "synthetic_recovery_metrics.csv", index=False)
    agg = (
        ev.groupby("family")
        .agg(
            n=("sample_id", "count"),
            mean_ARI=("ARI", "mean"),
            mean_boundary_F1_pm1=("boundary_f1_pm1", "mean"),
            frac_exact_boundaries=("boundary_f1_pm1", lambda x: float((x >= 0.999).mean())),
            mean_true_K=("true_K", "mean"),
            mean_pred_K=("pred_K", "mean"),
            mean_abs_slope_error=("mean_abs_slope_error", "mean"),
        )
        .reset_index()
    )
    agg.to_csv(T2 / "synthetic_recovery_by_family.csv", index=False)
    return ev, agg


def main():
    t0 = time.time()
    scenarios = generate_synthetic_corpus(seed=20261217)
    manifest, series, gt = scenarios_to_frames(scenarios)
    manifest.to_csv(SYN_DATA / "synthetic_manifest.csv", index=False)
    series.to_csv(SYN_DATA / "synthetic_series.csv", index=False)
    gt.to_csv(SYN_DATA / "synthetic_ground_truth_segments.csv", index=False)
    manifest.to_parquet(SYN_DATA / "synthetic_manifest.parquet", index=False)
    series.to_parquet(SYN_DATA / "synthetic_series.parquet", index=False)
    print(f"Generated {len(scenarios)} synthetic scenarios, series rows={len(series)}, gt segments={len(gt)}")

    ver = write_proofs(scenarios)
    print(f"Proof programs: {int(ver.verified.sum())}/{len(ver)} verified")

    ev, agg = evaluate_segmentation(manifest, series, gt)
    summary = {
        "n_scenarios": int(len(manifest)),
        "labels": manifest["label_name"].value_counts().to_dict(),
        "families": manifest["family"].value_counts().to_dict(),
        "proof_programs_total": int(len(ver)),
        "proof_programs_verified": int(ver["verified"].sum()),
        "all_proofs_verified": bool(ver["verified"].all()),
        "segmentation_config": DEFAULT_ATTEMPT2_CONFIG.as_dict(),
        "recovery_overall": {
            "mean_ARI": float(ev["ARI"].mean()),
            "mean_boundary_F1_pm1": float(ev["boundary_f1_pm1"].mean()),
            "fraction_exact_boundaries": float((ev["boundary_f1_pm1"] >= 0.999).mean()),
            "mean_abs_slope_error": float(ev["mean_abs_slope_error"].mean()),
        },
        "recovery_by_family": agg.to_dict(orient="records"),
        "runtime_s": time.time() - t0,
    }
    with open(T2 / "synthetic_corpus_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
    print(agg.round(3).to_string(index=False))
    print(json.dumps(summary["recovery_overall"], ensure_ascii=False, indent=2))
    print(f"Done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
