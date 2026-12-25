"""Corpus discovery, metadata loading and Full-GC After-GC extraction.

Data source of truth
--------------------
* ``bundle.json`` -> ``gc`` list contains GC heap-summary events extracted
  from the JFR recording.  We use ONLY events with ``name == "G1Full"`` and
  ``when == "After GC"`` (Full GC, after-GC heap usage in MiB).
* ``metadata.json`` / ``info.json`` -> scenario description, parameters,
  run identifier, labels.
* The recording window is ``[recording.startSec, recording.endSec]``.
  Events outside this window are excluded from the window time series and
  counted separately during the audit.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .paths import ALLOWED_SOURCES, FORBIDDEN_HINT, get_data_root


@dataclass
class FullGCExtraction:
    """Result of extracting Full GC After-GC events from one bundle."""

    series: pd.DataFrame  # columns: t_abs, t_rel_s, heap_mib, gc_id
    n_before_total: int
    n_after_total: int
    n_before_in_window: int
    n_after_in_window: int
    n_before_before_start: int
    n_after_before_start: int
    n_before_after_end: int
    n_after_after_end: int
    unmatched_before_ids: list[Any] = field(default_factory=list)
    unmatched_after_ids: list[Any] = field(default_factory=list)
    duplicate_gc_ids: list[Any] = field(default_factory=list)
    non_finite_heap: int = 0
    non_finite_time: int = 0
    raw_order_monotonic: bool = True  # order of all G1Full events in bundle.gc
    raw_duplicate_timestamps: int = 0
    raw_after_order_monotonic: bool = True  # raw order of After-GC subset
    raw_after_duplicate_timestamps: int = 0


def label_from_folder_name(name: str) -> int | None:
    """Infer scenario label (1=leak, 0=benign) from a folder name.

    Folder names of the allowed corpus always contain either LEAK or BENIGN.
    Returns None if neither/both tokens are present.
    """
    upper = name.upper()
    has_leak = "LEAK" in upper
    has_benign = "BENIGN" in upper
    if has_leak == has_benign:
        return None
    return 1 if has_leak else 0


def source_group_of(source_batch: str) -> str:
    if source_batch.startswith("benign_v10a"):
        return "benign_v10a"
    if source_batch == "controlling-stake":
        return "controlling-stake"
    if source_batch == "newtests_full":
        return "newtests_full"
    raise ValueError(f"Unknown source batch: {source_batch}")


def family_of(metadata: dict[str, Any], source_group: str) -> str:
    """Return a coarse semantic family used for reporting and grouping.

    * benign_v10a and newtests_full: the dataset already provides a family
      label in ``scenario_class`` (e.g. ``benign_bounded_cache``).
    * controlling-stake: every scenario has a unique mechanism class; the
      common umbrella is bounded/replaced heap state (benign) or monotone
      retention (leak).  The granular class stays available separately in
      ``scenario_class`` and is used as the CV group key.
    """
    if source_group == "controlling-stake":
        return "cs_benign" if metadata.get("scenario_type") == "benign" else "cs_leak"
    return str(metadata.get("scenario_class"))


def discover_run_dirs(data_root: Path | None = None) -> list[tuple[str, Path]]:
    """Discover run directories only in the allowed source batches."""
    root = Path(data_root) if data_root is not None else get_data_root()
    found: list[tuple[str, Path]] = []
    for source in ALLOWED_SOURCES:
        src_dir = root / source
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Allowed source directory not found: {src_dir}")
        for p in sorted(src_dir.iterdir()):
            if p.is_dir():
                found.append((source, p))
    return found


def _read_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def extract_full_gc_series(bundle: dict[str, Any]) -> FullGCExtraction:
    """Extract Full GC After-GC series within the recording window."""
    rec = bundle["recording"]
    start, end = float(rec["startSec"]), float(rec["endSec"])
    gcs = bundle.get("gc", [])
    full = [g for g in gcs if g.get("name") == "G1Full"]
    before = [g for g in full if g.get("when") == "Before GC"]
    after = [g for g in full if g.get("when") == "After GC"]

    # Raw-order diagnostics
    raw_times = [float(g["t"]) for g in full if g.get("t") is not None]
    raw_order_monotonic = all(b >= a for a, b in zip(raw_times, raw_times[1:]))
    raw_dups = len(raw_times) - len(set(raw_times))
    after_raw_times = [float(g["t"]) for g in after if g.get("t") is not None]
    after_order_monotonic = all(b >= a for a, b in zip(after_raw_times, after_raw_times[1:]))
    after_raw_dups = len(after_raw_times) - len(set(after_raw_times))

    # Pairing diagnostics by gcId
    before_ids = [g.get("gcId") for g in before]
    after_ids = [g.get("gcId") for g in after]
    dup_after = sorted({i for i in after_ids if after_ids.count(i) > 1})
    un_before = sorted(set(before_ids) - set(after_ids), key=str)
    un_after = sorted(set(after_ids) - set(before_ids), key=str)

    def _in_window(g: dict[str, Any]) -> bool:
        return start <= float(g["t"]) <= end

    rows = []
    non_finite_heap = 0
    non_finite_time = 0
    for g in after:
        t = g.get("t")
        h = g.get("heapUsedMiB")
        if t is None or not math.isfinite(float(t)):
            non_finite_time += 1
            continue
        if h is None or not math.isfinite(float(h)):
            non_finite_heap += 1
            continue
        rows.append(
            {
                "t_abs": float(t),
                "t_rel_s": float(t) - start,
                "heap_mib": float(h),
                "gc_id": g.get("gcId"),
            }
        )
    df = pd.DataFrame(rows, columns=["t_abs", "t_rel_s", "heap_mib", "gc_id"])
    if len(df):
        df = df.sort_values("t_abs", kind="mergesort").reset_index(drop=True)
    in_win_mask = (df["t_abs"] >= start) & (df["t_abs"] <= end) if len(df) else pd.Series(dtype=bool)
    df_win = df.loc[in_win_mask].reset_index(drop=True) if len(df) else df.copy()

    return FullGCExtraction(
        series=df_win,
        n_before_total=len(before),
        n_after_total=len(after),
        n_before_in_window=sum(1 for g in before if _in_window(g)),
        n_after_in_window=int(in_win_mask.sum()) if len(df) else 0,
        n_before_before_start=sum(1 for g in before if float(g["t"]) < start),
        n_after_before_start=sum(1 for g in after if float(g["t"]) < start),
        n_before_after_end=sum(1 for g in before if float(g["t"]) > end),
        n_after_after_end=sum(1 for g in after if float(g["t"]) > end),
        unmatched_before_ids=un_before,
        unmatched_after_ids=un_after,
        duplicate_gc_ids=dup_after,
        non_finite_heap=non_finite_heap,
        non_finite_time=non_finite_time,
        raw_order_monotonic=raw_order_monotonic,
        raw_duplicate_timestamps=raw_dups,
        raw_after_order_monotonic=after_order_monotonic,
        raw_after_duplicate_timestamps=after_raw_dups,
    )


@dataclass
class RunData:
    source_batch: str
    source_group: str
    folder: str
    path: Path
    sample_id: str
    scenario_id: str
    run_id: str
    label: int
    label_name: str
    metadata: dict[str, Any]
    recording: dict[str, float]
    extraction: FullGCExtraction
    # Optional lightweight fields from result.json (never used as features)
    old_result_n_gc: int | None = None
    old_result_series_n: int | None = None
    old_result_verdict: str | None = None
    old_result_labels: list[str] = field(default_factory=list)
    raw_sample_audit: dict[str, Any] = field(default_factory=dict)


def load_run(source_batch: str, run_dir: Path) -> RunData:
    """Load one experimental run from disk."""
    if source_batch not in ALLOWED_SOURCES:
        raise ValueError(FORBIDDEN_HINT + f" Got: {source_batch}")
    info = _read_json(run_dir / "info.json")
    meta = _read_json(run_dir / "metadata.json")
    bundle = _read_json(run_dir / "bundle.json")
    result = _read_json(run_dir / "result.json")

    scenario = info.get("scenario", {})
    scenario_id = str(meta.get("scenario_id") or scenario.get("scenario_id"))
    run_id = str(info.get("run_id"))
    label = int(meta["scenario_type"] == "leak")
    label_name = "leak" if label == 1 else "benign"

    # Consistency checks between all labels/sources
    folder_label = label_from_folder_name(run_dir.name)
    if folder_label != label:
        raise ValueError(
            f"Label mismatch in {run_dir}: folder={folder_label}, metadata={label}"
        )
    if scenario.get("scenario_type") != meta.get("scenario_type"):
        raise ValueError(f"info/metadata scenario_type mismatch in {run_dir}")
    if result.get("scenarioType") != meta.get("scenario_type"):
        raise ValueError(f"result/metadata scenario_type mismatch in {run_dir}")

    extraction = extract_full_gc_series(bundle)
    rec = bundle["recording"]
    recording = {
        "start_sec": float(rec["startSec"]),
        "end_sec": float(rec["endSec"]),
        "duration_sec": float(rec["endSec"]) - float(rec["startSec"]),
        "jvm_start_sec": float(rec.get("jvmStartSec", float("nan"))),
    }

    ch_g1 = result.get("channels", {}).get("G1", {})
    old_series = ch_g1.get("series", []) if isinstance(ch_g1, dict) else []
    return RunData(
        source_batch=source_batch,
        source_group=source_group_of(source_batch),
        folder=run_dir.name,
        path=run_dir,
        sample_id=scenario_id,
        scenario_id=scenario_id,
        run_id=run_id,
        label=label,
        label_name=label_name,
        metadata=meta,
        recording=recording,
        extraction=extraction,
        old_result_n_gc=ch_g1.get("nGc"),
        old_result_series_n=len(old_series),
        old_result_verdict=result.get("verdicts", {})
        .get("H_heap", {})
        .get("verdict"),
        old_result_labels=list(ch_g1.get("labels", []) or []),
    )


def load_all_runs(data_root: Path | None = None) -> list[RunData]:
    """Load all allowed runs in deterministic order."""
    runs = [load_run(src, p) for src, p in discover_run_dirs(data_root)]
    return runs


def runs_to_frame(runs: Iterable[RunData]) -> pd.DataFrame:
    """Quick dataframe view (one row per run/window) with series pointer."""
    rows = []
    for r in runs:
        rows.append(
            {
                "sample_id": r.sample_id,
                "scenario_id": r.scenario_id,
                "run_id": r.run_id,
                "source_batch": r.source_batch,
                "source_group": r.source_group,
                "folder": r.folder,
                "label": r.label,
                "label_name": r.label_name,
                "n_points": len(r.extraction.series),
            }
        )
    return pd.DataFrame(rows)
