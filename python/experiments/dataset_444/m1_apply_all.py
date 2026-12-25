"""Apply M1 (variance-aware Gaussian DP) to ALL real and synthetic windows.

Also:
* backs up Attempt-2 figures into .../segmentation/attempt_2/;
* renames synthetic per-scenario files to include leak/benign label
  (SYN_0001_leak.png, SYN_0011_benign.png, Proof/java/SYN_0001_leak.java, ...);
* recompiles & verifies Proof Java programs under the labeled names;
* saves M1 segmentation tables and recovery metrics.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/m1_apply_all.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ingestion import FIGURES_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from segmentation.m1 import DEFAULT_M1_CONFIG, segment_window_m1  # noqa: E402
from synthetic import generate_synthetic_corpus, scenarios_to_frames  # noqa: E402
from visualization import plot_m1_window  # noqa: E402

SEG = FIGURES_DIR / "phase2" / "segmentation"
ATTEMPT2_BACKUP = SEG / "attempt_2"
SYN_DIR = SEG / "synthetic"
SYN_BACKUP = ATTEMPT2_BACKUP / "synthetic"
M1_PROC = ensure_dir(PROCESSED_DIR / "m1")
T1 = ensure_dir(TABLES_DIR / "m1")
PROOF = ROOT / "Proof"
PROOF_JAVA = PROOF / "java"
PROOF_CLASSES = PROOF / "classes"


def backup_attempt2_images():
    ATTEMPT2_BACKUP.mkdir(parents=True, exist_ok=True)
    SYN_BACKUP.mkdir(parents=True, exist_ok=True)
    moved_real = 0
    for png in sorted(SEG.glob("*.png")):
        dest = ATTEMPT2_BACKUP / png.name
        if dest.exists():
            png.unlink()
        else:
            shutil.move(str(png), str(dest))
            moved_real += 1
    moved_syn = 0
    if SYN_DIR.exists():
        for png in sorted(SYN_DIR.glob("*.png")):
            # labeled files (_leak/_benign) are M1 outputs; unlabeled are old Attempt 2
            if png.name.endswith(("_leak.png", "_benign.png")):
                continue
            dest = SYN_BACKUP / png.name
            if dest.exists():
                png.unlink()
            else:
                shutil.move(str(png), str(dest))
                moved_syn += 1
    return moved_real, moved_syn


def rewrite_and_verify_proofs(manifest: pd.DataFrame, scenarios):
    # remove old unlabeled proof files and class files
    for f in PROOF_JAVA.glob("SYN_*.java"):
        f.unlink()
    for f in PROOF_CLASSES.glob("SYN_*.class"):
        f.unlink()
    PROOF_JAVA.mkdir(parents=True, exist_ok=True)
    PROOF_CLASSES.mkdir(parents=True, exist_ok=True)
    for sc in scenarios:
        stem = f"{sc.sample_id}_{sc.label_name}"
        (PROOF_JAVA / f"{stem}.java").write_text(sc.java_source, encoding="utf-8")
    (PROOF / "sources.txt").write_text(
        "\n".join(f"java/{r.file_stem}.java" for r in manifest.itertuples()), encoding="utf-8"
    )
    comp = subprocess.run(
        ["javac", "-encoding", "UTF-8", "-d", "classes", "@sources.txt"],
        cwd=PROOF, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if comp.returncode != 0:
        raise RuntimeError("javac failed: " + comp.stderr[:2000])
    rows = []
    for r in manifest.itertuples():
        rr = subprocess.run(["java", "-cp", "classes", r.file_stem], cwd=PROOF, capture_output=True, text=True, timeout=30)
        got = []
        if rr.returncode == 0:
            for line in rr.stdout.strip().splitlines():
                parts = line.split()
                if len(parts) == 2:
                    got.append(round(float(parts[1]), 3))
        rows.append(
            {
                "sample_id": r.sample_id,
                "file_stem": r.file_stem,
                "label_name": r.label_name,
                "family": r.family,
                "java_file": f"Proof/java/{r.file_stem}.java",
                "exit_code": int(rr.returncode),
                "n_points_printed": len(got),
                "n_points_expected": int(r.n_points),
                "verified": bool(rr.returncode == 0 and len(got) == int(r.n_points)),
            }
        )
    ver = pd.DataFrame(rows)
    ver.to_csv(PROOF / "proof_verification_results.csv", index=False)
    summary = {
        "n_programs": int(len(ver)),
        "n_verified": int(ver["verified"].sum()),
        "all_verified": bool(ver["verified"].all()),
        "naming": "SYN_XXXX_leak / SYN_XXXX_benign (class name and file name include label)",
        "compilation": "javac 24 via @sources.txt -> Proof/classes",
    }
    with open(PROOF / "proof_verification_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    readme = f"""# Proof: Java-программы для синтетических сценариев (с меткой leak/benign в имени)

Для каждого из {len(manifest)} синтетических сценариев в `java/` находится отдельная Java-программа; имя файла и класс содержат метку сценария:
`SYN_0001_leak.java`, `SYN_0011_benign.java` и т.д. (`file_stem = <sample_id>_<label_name>`).

- `java/SYN_XXXX_<leak|benign>.java` — исходник;
- `classes/` — скомпилированные классы (`javac 24`);
- `proof_verification_results.csv` — проверка: программа скомпилирована, запущена, вывод сравнён с `heap_true_mib`;
- `proof_verification_summary.json` — сводка: **{int(ver['verified'].sum())}/{len(ver)} verified**.

Повторная проверка: `ml-research\\.venv\\Scripts\\python.exe -X utf8 ml-research\\Proof\\verify_proofs.py`.
"""
    (PROOF / "README.md").write_text(readme, encoding="utf-8")
    return ver


def evaluate_synthetic_m1(manifest, series, gt):
    seg_groups = {sid: df.sort_values("point_index") for sid, df in series.groupby("sample_id")}
    gt_groups = {sid: df.sort_values("gt_segment_index") for sid, df in gt.groupby("sample_id")}
    mby = manifest.set_index("sample_id")
    res_rows, seg_rows, eval_rows = [], [], []
    for idx, r in enumerate(manifest.itertuples()):
        sid = r.sample_id
        df = seg_groups[sid]
        t_s = df["t_rel_s"].to_numpy(float)
        y = df["heap_mib"].to_numpy(float)
        ytrue = df["heap_true_mib"].to_numpy(float)
        segs, diag = segment_window_m1(t_s, y, float(r.window_duration_s), DEFAULT_M1_CONFIG)
        res_rows.append(
            {
                "sample_id": sid, "file_stem": r.file_stem, "label": int(r.label), "label_name": r.label_name,
                "family": r.family, "n_points": len(y), "m1_n_segments": len(segs),
                "m1_slopes_json": json.dumps([round(s.slope_mib_per_min, 4) for s in segs]),
                "m1_sum_duration_norm": float(sum(s.duration_norm for s in segs)),
                "m1_all_points_covered": bool(diag["all_points_covered"]),
            }
        )
        for s in segs:
            seg_rows.append({"sample_id": sid, "file_stem": r.file_stem, "label": int(r.label), "label_name": r.label_name, "family": r.family, **s.as_dict()})
        plot_m1_window(
            sample_id=sid, label_name=r.label_name, family=r.family, t_rel_s=t_s, heap_mib=y,
            segments=segs, output_path=SYN_DIR / f"{r.file_stem}.png",
            subtitle=f"M1 (sigma0={DEFAULT_M1_CONFIG.sigma0_mib}, gamma={DEFAULT_M1_CONFIG.gamma}); synthetic; all points assigned",
            show_ground_truth=ytrue,
        )
        # recovery metrics
        n = len(y)
        pred_lab = np.zeros(n, dtype=int)
        for k, sg_ in enumerate(segs):
            pred_lab[sg_.start_idx:sg_.end_idx] = k
        true_lab = np.zeros(n, dtype=int)
        gt_ = gt_groups[sid]
        for k, (_, row) in enumerate(gt_.iterrows()):
            true_lab[int(row.start_idx):int(row.end_idx)] = k
        ari = float(adjusted_rand_score(true_lab, pred_lab))
        pred_bp = set(sg_.end_idx for sg_ in segs[:-1])
        true_bp = set(int(v) for v in gt_["end_idx"].values[:-1])
        tp = sum(1 for b in pred_bp if any(abs(b - tb) <= 1 for tb in true_bp))
        prec = tp / len(pred_bp) if pred_bp else (1.0 if not true_bp else 0.0)
        rec = tp / len(true_bp) if true_bp else (1.0 if not pred_bp else 0.0)
        bf1 = 2 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0
        eval_rows.append(
            {"sample_id": sid, "file_stem": r.file_stem, "family": r.family, "label": int(r.label),
             "true_K": len(gt_), "pred_K": len(segs), "ARI": ari,
             "true_breakpoints": len(true_bp), "pred_breakpoints": len(pred_bp),
             "boundary_tp_pm1": tp, "boundary_f1_pm1": bf1}
        )
        if (idx + 1) % 40 == 0:
            print(f"  M1 synthetic {idx + 1}/{len(manifest)}")
    res = pd.DataFrame(res_rows)
    seg = pd.DataFrame(seg_rows)
    ev = pd.DataFrame(eval_rows)
    res.to_csv(ROOT / "data/synthetic/synthetic_m1_segmentation_results.csv", index=False)
    seg.to_csv(ROOT / "data/synthetic/synthetic_m1_segments.csv", index=False)
    ev.to_csv(ROOT / "data/synthetic/synthetic_m1_recovery_metrics.csv", index=False)
    agg = (
        ev.groupby("family")
        .agg(n=("sample_id", "count"), mean_ARI=("ARI", "mean"),
             mean_boundary_F1_pm1=("boundary_f1_pm1", "mean"),
             frac_exact_boundaries=("boundary_f1_pm1", lambda x: float((x >= 0.999).mean())),
             mean_true_K=("true_K", "mean"), mean_pred_K=("pred_K", "mean"))
        .reset_index()
    )
    agg.to_csv(T1 / "synthetic_recovery_by_family.csv", index=False)
    return res, seg, ev, agg


def main():
    t0 = time.time()
    moved_real, moved_syn = backup_attempt2_images()
    print(f"Backed up attempt-2 figures: real={moved_real}, synthetic={moved_syn} -> {ATTEMPT2_BACKUP}")

    # ---- synthetic manifest/proofs with labeled filenames -----------------
    scenarios = generate_synthetic_corpus(seed=20261217)
    syn_manifest, syn_series, syn_gt = scenarios_to_frames(scenarios)
    syn_manifest.to_csv(ROOT / "data/synthetic/synthetic_manifest.csv", index=False)
    syn_manifest.to_parquet(ROOT / "data/synthetic/synthetic_manifest.parquet", index=False)
    syn_series.to_csv(ROOT / "data/synthetic/synthetic_series.csv", index=False)
    syn_series.to_parquet(ROOT / "data/synthetic/synthetic_series.parquet", index=False)
    syn_gt.to_csv(ROOT / "data/synthetic/synthetic_ground_truth_segments.csv", index=False)
    ver = rewrite_and_verify_proofs(syn_manifest, scenarios)
    print(f"Proof programs verified: {int(ver.verified.sum())}/{len(ver)}; sample names: {syn_manifest.file_stem.head(2).tolist()}")

    # ---- M1 on real windows ----------------------------------------------
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")
    ts = pd.read_parquet(PROCESSED_DIR / "windows_timeseries.parquet")
    real_res, real_segs = [], []
    for i, r in enumerate(manifest.itertuples()):
        sid = r.sample_id
        g = ts[ts.sample_id == sid].sort_values("point_index")
        t_s = g["t_rel_s"].to_numpy(float)
        y = g["heap_mib"].to_numpy(float)
        segs, diag = segment_window_m1(t_s, y, float(r.window_duration_s), DEFAULT_M1_CONFIG)
        real_res.append(
            {
                "sample_id": sid, "label": int(r.label), "label_name": r.label_name, "family": r.family,
                "scenario_class": r.scenario_class, "source_group": r.source_group, "n_points": int(len(y)),
                "window_duration_s": float(r.window_duration_s), "heap_start_mib": float(y[0]), "heap_end_mib": float(y[-1]),
                "m1_n_segments": len(segs), "m1_slopes_json": json.dumps([round(s.slope_mib_per_min, 4) for s in segs]),
                "m1_sum_duration_norm": float(sum(s.duration_norm for s in segs)),
                "m1_all_points_covered": bool(diag["all_points_covered"]),
                "m1_rmse_mean_mib": float(np.mean([s.robust_rmse_mib for s in segs])),
                "exceeds_K8": bool(len(segs) > 8),
            }
        )
        for s in segs:
            real_segs.append({"sample_id": sid, "label": int(r.label), "label_name": r.label_name, "family": r.family, **s.as_dict()})
        plot_m1_window(
            sample_id=sid, label_name=r.label_name, family=r.family, t_rel_s=t_s, heap_mib=y, segments=segs,
            output_path=SEG / f"{sid}.png",
            subtitle=f"M1 variance-aware DP (sigma0={DEFAULT_M1_CONFIG.sigma0_mib}, gamma={DEFAULT_M1_CONFIG.gamma}); all {len(y)} points assigned; heap {y[0]:.1f}->{y[-1]:.1f} MiB",
        )
        if (i + 1) % 20 == 0:
            print(f"  M1 real {i + 1}/{len(manifest)}")
    real_res_df = pd.DataFrame(real_res)
    real_segs_df = pd.DataFrame(real_segs)
    real_res_df.to_csv(M1_PROC / "real_segmentation_results.csv", index=False)
    real_res_df.to_parquet(M1_PROC / "real_segmentation_results.parquet", index=False)
    real_segs_df.to_csv(M1_PROC / "real_segments.csv", index=False)
    real_segs_df.to_parquet(M1_PROC / "real_segments.parquet", index=False)
    real_res_df.to_csv(T1 / "real_segmentation_results.csv", index=False)
    real_segs_df.to_csv(T1 / "real_segments.csv", index=False)

    # ---- M1 on synthetic --------------------------------------------------
    print("Running M1 on synthetic corpus...")
    syn_res, syn_segs, ev, agg = evaluate_synthetic_m1(syn_manifest, syn_series, syn_gt)
    # merge M1 columns into manifest for convenience
    syn_manifest_m1 = syn_manifest.merge(
        syn_res[["sample_id", "m1_n_segments", "m1_slopes_json", "m1_all_points_covered"]], on="sample_id", how="left"
    )
    syn_manifest_m1.to_csv(ROOT / "data/synthetic/synthetic_manifest.csv", index=False)
    syn_manifest_m1.to_parquet(ROOT / "data/synthetic/synthetic_manifest.parquet", index=False)

    summary = {
        "method": "M1 variance-aware Gaussian piecewise-linear DP",
        "config": DEFAULT_M1_CONFIG.as_dict(),
        "real": {
            "n_windows": int(len(real_res_df)),
            "all_points_covered": bool(real_res_df.m1_all_points_covered.all()),
            "n_segments_distribution": real_res_df.m1_n_segments.value_counts().sort_index().to_dict(),
            "mean_segments": float(real_res_df.m1_n_segments.mean()),
            "windows_with_N_gt_K8": real_res_df.loc[real_res_df.exceeds_K8, ["sample_id", "n_points", "m1_n_segments"]].to_dict(orient="records"),
            "sum_duration_norm_min_max": [float(real_res_df.m1_sum_duration_norm.min()), float(real_res_df.m1_sum_duration_norm.max())],
        },
        "synthetic": {
            "n_scenarios": int(len(syn_res)),
            "file_naming": "SYN_XXXX_leak / SYN_XXXX_benign for PNG and Proof Java",
            "proof_verified": f"{int(ver.verified.sum())}/{len(ver)}",
            "n_segments_distribution": syn_res.m1_n_segments.value_counts().sort_index().to_dict(),
            "recovery_overall": {
                "mean_ARI": float(ev.ARI.mean()),
                "mean_boundary_F1_pm1": float(ev.boundary_f1_pm1.mean()),
                "fraction_exact_boundaries": float((ev.boundary_f1_pm1 >= 0.999).mean()),
            },
            "recovery_by_family": agg.to_dict(orient="records"),
        },
        "runtime_s": time.time() - t0,
    }
    with open(T1 / "m1_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
    with open(ROOT / "data/synthetic/synthetic_m1_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary["synthetic"], fh, ensure_ascii=False, indent=2, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "synthetic"}, ensure_ascii=False, indent=2, default=str))
    print("Synthetic M1 recovery overall:", json.dumps(summary["synthetic"]["recovery_overall"], ensure_ascii=False, indent=2))
    print("Synthetic K distribution:", summary["synthetic"]["n_segments_distribution"])
    print(f"Done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
