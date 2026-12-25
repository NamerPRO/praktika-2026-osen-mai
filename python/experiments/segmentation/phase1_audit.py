"""Phase 1 - experimental corpus audit and labeling review.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase1_audit.py
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from features.theil_sen import theil_sen_slope_mib_per_min  # noqa: E402
from ingestion import (  # noqa: E402
    ALLOWED_SOURCES,
    FIGURES_DIR,
    PROCESSED_DIR,
    TABLES_DIR,
    ensure_dir,
    family_of,
    get_data_root,
    load_all_runs,
    load_corpus,
)
from ingestion.load_corpus import discover_run_dirs, source_group_of  # noqa: E402
from preprocessing import MIN_POINTS_FOR_SEGMENTATION  # noqa: E402

P1_TABLES = ensure_dir(TABLES_DIR / "phase1")
P1_FIGS = ensure_dir(FIGURES_DIR / "phase1")
ensure_dir(PROCESSED_DIR)


def raw_samples_audit(run_dir: Path) -> dict[str, object]:
    """Stream raw_samples.jsonl and collect basic telemetry integrity stats."""
    n = 0
    t_first = t_last = None
    prev = None
    non_mono = 0
    duplicates = 0
    dt_min = float("inf")
    dt_max = 0.0
    last_full = None
    parse_errors = 0
    with open(run_dir / "raw_samples.jsonl", "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                parse_errors += 1
                continue
            t = rec.get("t")
            if t is None:
                parse_errors += 1
                continue
            t = float(t)
            if n == 0:
                t_first = t
            if prev is not None:
                dt = t - prev
                if dt < 0:
                    non_mono += 1
                if dt == 0:
                    duplicates += 1
                if dt > 0:
                    dt_min = min(dt_min, dt)
                    dt_max = max(dt_max, dt)
            prev = t
            t_last = t
            last_full = rec.get("gcFullCount")
            n += 1
    return {
        "raw_n_samples": n,
        "raw_parse_errors": parse_errors,
        "raw_t_first": t_first,
        "raw_t_last": t_last,
        "raw_non_monotonic": non_mono,
        "raw_duplicate_timestamps": duplicates,
        "raw_dt_min_s": dt_min if math.isfinite(dt_min) else float("nan"),
        "raw_dt_max_s": dt_max if n > 1 else float("nan"),
        "raw_gcFullCount_last": last_full,
    }


def ols_r2(t_min: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    if len(y) < 2:
        return float("nan"), float("nan")
    X = np.c_[t_min, np.ones_like(t_min)]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ beta
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return float(beta[0]), r2


def main() -> None:
    data_root = get_data_root()
    print("Data root:", data_root)
    runs = load_all_runs(data_root)
    print("Loaded runs:", len(runs))

    # Check discovered dirs vs allowed sources
    discovered = discover_run_dirs(data_root)
    assert all(src in ALLOWED_SOURCES for src, _ in discovered)

    rows = []
    raw_records = []
    for r in runs:
        meta = r.metadata
        ex = r.extraction
        s = ex.series
        t_rel = s["t_rel_s"].to_numpy(float)
        h = s["heap_mib"].to_numpy(float)
        n = len(s)
        label = r.label

        slope_ts = float("nan")
        r2 = float("nan")
        tail_slope = float("nan")
        if n >= 3:
            slope_ts = theil_sen_slope_mib_per_min(t_rel, h)
            _, r2 = ols_r2(t_rel / 60.0, h)
        if n >= 4:
            k_tail = max(4, int(math.ceil(0.25 * n)))
            tail_slope = theil_sen_slope_mib_per_min(t_rel[-k_tail:], h[-k_tail:])

        raw_audit = raw_samples_audit(r.path)
        raw_records.append({"sample_id": r.sample_id, **raw_audit})

        d = s["t_abs"].diff() if n > 1 else pd.Series(dtype=float)
        dts = s["t_rel_s"].diff().dropna().to_numpy(float)
        dense_flag = n > 40
        short_gap = bool(len(dts) and np.min(dts) < 1.0)

        # quality flags
        qflags: list[str] = []
        if ex.n_after_after_end or ex.n_after_before_start or ex.n_before_after_end or ex.n_before_before_start:
            qflags.append("EVENTS_OUTSIDE_RECORDING_WINDOW")
        if dense_flag:
            qflags.append("HIGH_FREQUENCY_FULL_GC")
        if short_gap:
            qflags.append("SHORT_INTER_FULL_GC_GAP")
        if n < MIN_POINTS_FOR_SEGMENTATION:
            qflags.append("INSUFFICIENT_FULL_GC_OBSERVATIONS")
        if ex.duplicate_gc_ids or ex.unmatched_before_ids or ex.unmatched_after_ids or ex.n_before_total != ex.n_after_total:
            qflags.append("UNPAIRED_FULL_GC_EVENTS")
        if ex.non_finite_heap or ex.non_finite_time:
            qflags.append("NON_FINITE_VALUES")
        if ex.raw_after_duplicate_timestamps or ex.raw_after_order_monotonic is False:
            qflags.append("RAW_AFTER_GC_ORDER_OR_DUPLICATES")
        if ex.raw_duplicate_timestamps:
            qflags.append("RAW_DUPLICATE_TIMESTAMPS")
        if not ex.raw_order_monotonic:
            # The full GC event list mixes Before/After records and is not
            # always sorted; this is informational and is repaired by sorting.
            qflags.append("RAW_EVENT_LIST_UNSORTED_INFO")
        old_filtered = (r.old_result_series_n is not None) and (r.old_result_series_n != n)
        if old_filtered:
            qflags.append("OLD_STAGE1_SERIES_LENGTH_DIFFERS")

        # ambiguity flags (declared in metadata + observed data-driven)
        combo = str(meta.get("combination", ""))
        growth = str(meta.get("expected_growth_pattern", ""))
        profile = str(meta.get("profile", ""))
        cls = str(meta.get("scenario_class", ""))
        af: list[str] = []
        if cls == "benign_warmup" or "WarmupThenStable" in combo:
            af.append("AMB_WARMUP")
        if label == 0 and (
            growth in {"fill_then_flat", "fill_then_release", "warmup_fill_flat"}
            or r.source_group == "controlling-stake"
        ):
            af.append("AMB_DECLARED_GROWTH_TO_PLATEAU_OR_RELEASE")
        if growth in {"delayed_linear", "accelerating"} or profile == "ramp_plateau":
            af.append("AMB_DECLARED_PLATEAU_TO_GROWTH_OR_ACCELERATION")
        if n < MIN_POINTS_FOR_SEGMENTATION:
            af.append("AMB_INSUFFICIENT_OBSERVATIONS")
        if dense_flag or short_gap:
            af.append("AMB_UNDEFINED_BEHAVIOR_HIGH_FREQ_OR_BURSTS")
        unresolved_growth = False
        if label == 0 and n >= 4 and math.isfinite(slope_ts) and math.isfinite(tail_slope) and math.isfinite(r2):
            if r2 > 0.8 and slope_ts > 0.5 and tail_slope > 0.3 * slope_ts and (h[-1] - h[0]) > 10.0:
                unresolved_growth = True
                af.append("AMB_OBSERVED_SUSTAINED_LINEAR_GROWTH")

        rows.append(
            {
                "sample_id": r.sample_id,
                "scenario_id": r.scenario_id,
                "run_id": r.run_id,
                "source_batch": r.source_batch,
                "source_group": r.source_group,
                "folder": r.folder,
                "label": label,
                "label_name": r.label_name,
                "family": family_of(meta, r.source_group),
                "group_key": cls,
                "scenario_class": cls,
                "combination": combo,
                "expected_growth_pattern": growth,
                "profile": profile,
                "description": meta.get("description", ""),
                "parameters_json": json.dumps(meta.get("parameters", {}), ensure_ascii=False, sort_keys=True),
                "seed": meta.get("seed"),
                "base_rps": meta.get("base_rps"),
                "base_concurrency": meta.get("base_concurrency"),
                "recording_start_sec": r.recording["start_sec"],
                "recording_end_sec": r.recording["end_sec"],
                "window_duration_s": r.recording["duration_sec"],
                "jvm_start_sec": r.recording["jvm_start_sec"],
                "n_full_before_total": ex.n_before_total,
                "n_full_after_total": ex.n_after_total,
                "n_points": n,
                "n_before_before_start": ex.n_before_before_start,
                "n_after_before_start": ex.n_after_before_start,
                "n_before_after_end": ex.n_before_after_end,
                "n_after_after_end": ex.n_after_after_end,
                "n_before_in_window": ex.n_before_in_window,
                "n_after_in_window": ex.n_after_in_window,
                "duplicate_timestamps": int(n - s["t_abs"].nunique()) if n else 0,
                "raw_order_monotonic_full_gc_list": ex.raw_order_monotonic,
                "raw_after_order_monotonic": ex.raw_after_order_monotonic,
                "raw_after_duplicate_timestamps": ex.raw_after_duplicate_timestamps,
                "non_finite_values": ex.non_finite_heap + ex.non_finite_time,
                "unmatched_before_ids": len(ex.unmatched_before_ids),
                "unmatched_after_ids": len(ex.unmatched_after_ids),
                "heap_first_mib": float(h[0]) if n else float("nan"),
                "heap_last_mib": float(h[-1]) if n else float("nan"),
                "heap_min_mib": float(np.min(h)) if n else float("nan"),
                "heap_max_mib": float(np.max(h)) if n else float("nan"),
                "first_full_gc_rel_s": float(t_rel[0]) if n else float("nan"),
                "last_full_gc_rel_s": float(t_rel[-1]) if n else float("nan"),
                "dt_min_s": float(np.min(dts)) if len(dts) else float("nan"),
                "dt_median_s": float(np.median(dts)) if len(dts) else float("nan"),
                "dt_max_s": float(np.max(dts)) if len(dts) else float("nan"),
                "global_slope_ts_mib_per_min": slope_ts,
                "global_ols_r2": r2,
                "tail_slope_ts_mib_per_min": tail_slope,
                "observed_unresolved_benign_growth": unresolved_growth,
                "old_result_nGc": r.old_result_n_gc,
                "old_result_series_n": r.old_result_series_n,
                "old_result_verdict": r.old_result_verdict,
                "old_result_labels": ";".join(r.old_result_labels),
                "quality_flags": ";".join(qflags),
                "ambiguity_flags": ";".join(af),
                "is_usable": n >= MIN_POINTS_FOR_SEGMENTATION
                and not any(f in qflags for f in ("DUPLICATE_TIMESTAMPS", "NON_MONOTONIC_TIME")),
                **{k: v for k, v in raw_audit.items()},
            }
        )

    manifest = pd.DataFrame(rows)
    # derived raw sample diagnostics
    manifest["raw_samples_t_last_rel_s"] = manifest["raw_t_last"] - manifest["recording_start_sec"]
    manifest["raw_samples_counter_diff"] = manifest["raw_gcFullCount_last"] - manifest["n_full_after_total"]
    manifest = manifest.drop(columns=["raw_t_first", "raw_t_last"])

    manifest.to_csv(PROCESSED_DIR / "windows_manifest.csv", index=False)
    manifest.to_parquet(PROCESSED_DIR / "windows_manifest.parquet", index=False)
    manifest.to_csv(P1_TABLES / "runs_manifest.csv", index=False)

    # ---- summary tables -------------------------------------------------
    source_counts = (
        manifest.groupby(["source_group", "source_batch", "label_name"])
        .size()
        .reset_index(name="n_windows")
    )
    source_counts.to_csv(P1_TABLES / "source_label_counts.csv", index=False)

    family_counts = (
        manifest.groupby(["family", "label_name", "source_group"])
        .size()
        .reset_index(name="n_windows")
        .sort_values(["label_name", "family"])
    )
    family_counts.to_csv(P1_TABLES / "family_counts.csv", index=False)

    cls_counts = (
        manifest.groupby(["scenario_class", "label_name"])
        .size()
        .reset_index(name="n_windows")
        .sort_values(["label_name", "scenario_class"])
    )
    cls_counts.to_csv(P1_TABLES / "scenario_class_counts.csv", index=False)

    # flags summary
    flag_rows = []
    for flag in [
        "AMB_WARMUP",
        "AMB_DECLARED_GROWTH_TO_PLATEAU_OR_RELEASE",
        "AMB_DECLARED_PLATEAU_TO_GROWTH_OR_ACCELERATION",
        "AMB_INSUFFICIENT_OBSERVATIONS",
        "AMB_UNDEFINED_BEHAVIOR_HIGH_FREQ_OR_BURSTS",
        "AMB_OBSERVED_SUSTAINED_LINEAR_GROWTH",
    ]:
        mask = manifest["ambiguity_flags"].str.split(";").apply(lambda xs: flag in xs)
        for lab in ["benign", "leak"]:
            mm = mask & (manifest["label_name"] == lab)
            if mm.sum():
                flag_rows.append(
                    {
                        "flag": flag,
                        "label_name": lab,
                        "n_windows": int(mm.sum()),
                        "sample_ids": ";".join(manifest.loc[mm, "sample_id"].tolist()),
                    }
                )
    amb_summary = pd.DataFrame(flag_rows)
    amb_summary.to_csv(P1_TABLES / "ambiguity_flag_counts.csv", index=False)

    qflag_rows = []
    for flag in [
        "EVENTS_OUTSIDE_RECORDING_WINDOW",
        "HIGH_FREQUENCY_FULL_GC",
        "SHORT_INTER_FULL_GC_GAP",
        "INSUFFICIENT_FULL_GC_OBSERVATIONS",
        "UNPAIRED_FULL_GC_EVENTS",
        "NON_FINITE_VALUES",
        "RAW_AFTER_GC_ORDER_OR_DUPLICATES",
        "RAW_DUPLICATE_TIMESTAMPS",
        "RAW_EVENT_LIST_UNSORTED_INFO",
        "OLD_STAGE1_SERIES_LENGTH_DIFFERS",
    ]:
        mask = manifest["quality_flags"].str.split(";").apply(lambda xs: flag in xs)
        if mask.sum():
            qflag_rows.append(
                {
                    "flag": flag,
                    "n_windows": int(mask.sum()),
                    "sample_ids": ";".join(manifest.loc[mask, "sample_id"].tolist()),
                }
            )
    pd.DataFrame(qflag_rows).to_csv(P1_TABLES / "data_quality_flag_counts.csv", index=False)

    ambiguous = manifest[manifest["ambiguity_flags"] != ""][
        [
            "sample_id",
            "label_name",
            "source_group",
            "scenario_class",
            "combination",
            "expected_growth_pattern",
            "profile",
            "n_points",
            "global_slope_ts_mib_per_min",
            "tail_slope_ts_mib_per_min",
            "global_ols_r2",
            "ambiguity_flags",
        ]
    ].sort_values(["label_name", "sample_id"])
    ambiguous.to_csv(P1_TABLES / "ambiguous_windows.csv", index=False)

    quality_issues = manifest[manifest["quality_flags"] != ""][
        [
            "sample_id",
            "label_name",
            "source_group",
            "scenario_class",
            "n_points",
            "n_before_before_start",
            "n_after_after_end",
            "dt_min_s",
            "old_result_series_n",
            "old_result_labels",
            "quality_flags",
        ]
    ].sort_values("sample_id")
    quality_issues.to_csv(P1_TABLES / "data_quality_issues.csv", index=False)

    # label consistency checks
    checks = []
    checks.append(
        {
            "check": "folder_name_token_vs_metadata_scenario_type",
            "n_checked": len(manifest),
            "n_mismatches": int(
                sum(
                    (load_corpus.label_from_folder_name(f) == (1 if l == "leak" else 0)) is False
                    for f, l in zip(manifest["folder"], manifest["label_name"])
                )
            ),
        }
    )
    for col, label in [
        ("scenario_id", "unique_scenario_id"),
        ("run_id", "unique_run_id"),
        ("folder", "unique_folder"),
        ("seed", "unique_seed"),
    ]:
        checks.append(
            {
                "check": label,
                "n_checked": len(manifest),
                "n_mismatches": int(len(manifest) - manifest[col].nunique()),
            }
        )
    checks.append(
        {
            "check": "one_to_one_scenario_id_to_run_id",
            "n_checked": len(manifest),
            "n_mismatches": int(
                len(
                    manifest.groupby("scenario_id")["run_id"].nunique()
                    .loc[lambda x: x != 1]
                )
            ),
        }
    )
    pd.DataFrame(checks).to_csv(P1_TABLES / "label_consistency_checks.csv", index=False)

    # old Stage 1 verdict crosstab (only context, never ground truth)
    old_ct = pd.crosstab(manifest["label_name"], manifest["old_result_verdict"])
    old_ct.to_csv(P1_TABLES / "old_stage1_verdicts.csv")
    old_filter = manifest[manifest["quality_flags"].str.contains("OLD_STAGE1_SERIES_LENGTH_DIFFERS")]
    old_filter[
        ["sample_id", "label_name", "n_points", "old_result_series_n", "old_result_labels", "old_result_verdict"]
    ].to_csv(P1_TABLES / "old_stage1_filtering_examples.csv", index=False)

    # process identity checks (overlapping wall-clock intervals must belong to
    # different independent JVM processes)
    pids = []
    for r in runs:
        with open(r.path / "info.json", "r", encoding="utf-8") as fh:
            inf = json.load(fh)
        pids.append(inf.get("pid"))
    n_unique_pids = len({p for p in pids if p is not None})
    manifest["pid"] = pids
    manifest.to_csv(PROCESSED_DIR / "windows_manifest.csv", index=False)
    manifest.to_parquet(PROCESSED_DIR / "windows_manifest.parquet", index=False)
    manifest.to_csv(P1_TABLES / "runs_manifest.csv", index=False)

    # overlaps of wall-clock recording intervals
    iv = manifest[["sample_id", "source_batch", "recording_start_sec", "recording_end_sec"]].sort_values(
        "recording_start_sec"
    )
    events = []
    for _, rr in iv.iterrows():
        events.append((rr["recording_start_sec"], 1, rr["sample_id"], rr["source_batch"]))
        events.append((rr["recording_end_sec"], -1, rr["sample_id"], rr["source_batch"]))
    events.sort(key=lambda x: (x[0], x[1]))
    active = set()
    max_conc = 0
    pair_overlaps = 0
    same_batch_overlaps = 0
    overlap_details = []
    # pairwise check for N=160 (~12k pairs) exact
    recs = iv.reset_index(drop=True)
    for i in range(len(recs)):
        for j in range(i + 1, len(recs)):
            a, b = recs.iloc[i], recs.iloc[j]
            if b["recording_start_sec"] < a["recording_end_sec"] and a["recording_start_sec"] < b["recording_end_sec"]:
                pair_overlaps += 1
                if a["source_batch"] == b["source_batch"]:
                    same_batch_overlaps += 1
                if len(overlap_details) < 10:
                    overlap_details.append(
                        {
                            "run_a": a["sample_id"],
                            "batch_a": a["source_batch"],
                            "run_b": b["sample_id"],
                            "batch_b": b["source_batch"],
                        }
                    )
    for t, typ, sid, batch in events:
        if typ == 1:
            active.add(sid)
            max_conc = max(max_conc, len(active))
        else:
            active.discard(sid)
    overlap_summary = pd.DataFrame(
        [
            {
                "n_runs": len(recs),
                "n_running_windows_definition": "one 1800 s recording per independent run (160 recording intervals)",
                "n_overlapping_wall_clock_interval_pairs": pair_overlaps,
                "n_same_batch_overlapping_pairs": same_batch_overlaps,
                "max_concurrent_recordings": max_conc,
                "n_unique_pids": int(n_unique_pids),
                "note": "Parallel execution of different independent JVM runs; one window per run, no shared data points.",
            }
        ]
    )
    overlap_summary.to_csv(P1_TABLES / "wall_clock_overlap_summary.csv", index=False)
    pd.DataFrame(overlap_details).to_csv(P1_TABLES / "wall_clock_overlap_examples.csv", index=False)

    # corpus summary json
    def _dist_stats(s: pd.Series) -> dict[str, float]:
        s = s.dropna().astype(float)
        return {
            "min": float(s.min()),
            "p25": float(s.quantile(0.25)),
            "median": float(s.median()),
            "p75": float(s.quantile(0.75)),
            "max": float(s.max()),
            "mean": float(s.mean()),
        }

    summary = {
        "data_root": str(data_root),
        "allowed_sources": list(ALLOWED_SOURCES),
        "n_run_directories": int(len(manifest)),
        "n_unique_scenario_ids": int(manifest["scenario_id"].nunique()),
        "n_unique_run_ids": int(manifest["run_id"].nunique()),
        "n_unique_seeds": int(manifest["seed"].nunique()),
        "n_windows": int(len(manifest)),
        "window_definition": "one 1800 s recording per independent run; T = recording.endSec - recording.startSec",
        "n_leak_windows": int((manifest["label"] == 1).sum()),
        "n_benign_windows": int((manifest["label"] == 0).sum()),
        "n_families_coarse": int(manifest["family"].nunique()),
        "n_scenario_classes_groups": int(manifest["group_key"].nunique()),
        "n_source_batches": int(manifest["source_batch"].nunique()),
        "total_full_gc_after_points_all": int(manifest["n_full_after_total"].sum()),
        "total_full_gc_after_points_in_window": int(manifest["n_points"].sum()),
        "window_duration_s": _dist_stats(manifest["window_duration_s"]),
        "points_per_window": _dist_stats(manifest["n_points"]),
        "points_per_window_benign": _dist_stats(manifest.loc[manifest.label == 0, "n_points"]),
        "points_per_window_leak": _dist_stats(manifest.loc[manifest.label == 1, "n_points"]),
        "global_theil_sen_slope_benign": _dist_stats(manifest.loc[manifest.label == 0, "global_slope_ts_mib_per_min"]),
        "global_theil_sen_slope_leak": _dist_stats(manifest.loc[manifest.label == 1, "global_slope_ts_mib_per_min"]),
        "global_ols_r2_leak_min": float(manifest.loc[manifest.label == 1, "global_ols_r2"].min()),
        "n_benign_with_slope_gt_0_5": int(
            ((manifest.label == 0) & (manifest.global_slope_ts_mib_per_min > 0.5)).sum()
        ),
        "n_ambiguous_windows_any": int((manifest["ambiguity_flags"] != "").sum()),
        "n_quality_flagged_windows": int((manifest["quality_flags"] != "").sum()),
        "old_stage1_verdict_crosstab": old_ct.to_dict(),
        "raw_samples": {
            "n_runs_with_nonmonotonic_or_duplicates": int(
                ((manifest.raw_non_monotonic > 0) | (manifest.raw_duplicate_timestamps > 0)).sum()
            ),
            "raw_dt_min_overall": float(manifest.raw_dt_min_s.min()),
            "raw_dt_max_overall": float(manifest.raw_dt_max_s.max()),
            "raw_counter_diff_distribution": manifest.raw_samples_counter_diff.value_counts().to_dict(),
            "raw_t_last_rel_min_max": [
                float(manifest.raw_samples_t_last_rel_s.min()),
                float(manifest.raw_samples_t_last_rel_s.max()),
            ],
        },
        "overlaps": {
            "overlapping_pairs": int(pair_overlaps),
            "same_batch_overlaps": int(same_batch_overlaps),
            "max_concurrent_recordings": int(max_conc),
            "n_unique_pids": int(n_unique_pids),
        },
    }
    with open(P1_TABLES / "corpus_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)

    # ---- figures --------------------------------------------------------
    plt.rcParams.update({"figure.dpi": 120, "font.size": 9})

    # 1 composition
    comp = manifest.groupby(["source_group", "label_name"]).size().unstack(fill_value=0)
    comp = comp.reindex(columns=["benign", "leak"], fill_value=0)
    ax = comp.plot(kind="bar", stacked=True, color=["#4c78a8", "#e45756"], figsize=(7, 3.5))
    ax.set_title("Corpus composition by source group")
    ax.set_ylabel("windows")
    ax.set_xlabel("source group")
    for i, (idx, row) in enumerate(comp.iterrows()):
        ax.text(i, row.sum() + 1, str(int(row.sum())), ha="center", fontsize=8)
    plt.tight_layout()
    plt.savefig(P1_FIGS / "corpus_composition.png")
    plt.close()

    # 2 points per window
    fig, ax = plt.subplots(figsize=(7, 3.5))
    bins = np.logspace(np.log10(10), np.log10(320), 24)
    ax.hist(manifest.loc[manifest.label == 0, "n_points"], bins=bins, alpha=0.6, label="benign", color="#4c78a8")
    ax.hist(manifest.loc[manifest.label == 1, "n_points"], bins=bins, alpha=0.7, label="leak", color="#e45756")
    ax.set_xscale("log")
    ax.set_xlabel("Full GC After-GC points per 1800 s window (log scale)")
    ax.set_ylabel("windows")
    ax.set_title("Number of Full GC observations per window")
    ax.legend()
    plt.tight_layout()
    plt.savefig(P1_FIGS / "points_per_window.png")
    plt.close()

    # 3 global slope distribution
    fig, ax = plt.subplots(figsize=(7, 3.5))
    data_b = manifest.loc[manifest.label == 0, "global_slope_ts_mib_per_min"].to_numpy()
    data_l = manifest.loc[manifest.label == 1, "global_slope_ts_mib_per_min"].to_numpy()
    ax.boxplot([data_b, data_l], tick_labels=["benign", "leak"], showfliers=False)
    rng = np.random.default_rng(0)
    ax.scatter(1 + rng.uniform(-0.08, 0.08, len(data_b)), data_b, s=10, alpha=0.5, color="#4c78a8")
    ax.scatter(2 + rng.uniform(-0.08, 0.08, len(data_l)), data_l, s=14, alpha=0.7, color="#e45756")
    ax.axhline(0.5, color="gray", ls="--", lw=0.8, label="0.5 MiB/min reference")
    ax.set_ylabel("global Theil-Sen slope, MiB/min")
    ax.set_title("Global Theil-Sen slope of Full GC After-GC heap per window")
    ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(P1_FIGS / "global_slope_by_label.png")
    plt.close()

    # 4 example series grid (real data)
    examples = [
        ("BENIGN_001", "benign: stable (flat)"),
        ("BENIGN_012", "benign: bounded cache fill -> plateau"),
        ("CS_BENIGN_03", "benign declared bounded: linear growth in window"),
        ("BENIGN_040", "benign: SoftRef release, dense Full GC bursts"),
        ("CS_LEAK_01", "leak: monotone linear"),
        ("NT_LEAK_SAWTOOTH", "leak: sawtooth growth"),
    ]
    run_by_id = {r.sample_id: r for r in runs}
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.5))
    for ax, (sid, title) in zip(axes.flat, examples):
        r = run_by_id[sid]
        s = r.extraction.series
        ax.plot(s["t_rel_s"] / 60.0, s["heap_mib"], marker="o", ms=3, lw=1)
        ax.set_title(f"{sid}\n{title}", fontsize=8)
        ax.set_xlabel("time, min")
        ax.set_ylabel("heap after Full GC, MiB")
        ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(P1_FIGS / "example_series_grid.png")
    plt.close()

    print("Phase 1 audit complete.")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("old_stage1_verdict_crosstab",)}, ensure_ascii=False, indent=2, default=str))
    print("Old verdict crosstab:\n", old_ct)


if __name__ == "__main__":
    main()
