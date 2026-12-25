"""Synthetic memory-behaviour corpus generator + Proof Java program emitter.

Each synthetic scenario is produced by an explicit sequence of JVM-like memory
operations on a retained set (add / evict oldest / clear / set level / toggle).
For every scenario a standalone Java program encoding exactly those operations
is written to ``Proof/java/<sample_id>.java``.  Running the program prints the
retained-heap trajectory (MiB) which matches the scenario's ``heap_true_mib``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

KIB = 1024
MIB = 1024 * 1024


def mib_to_bytes(mib: float) -> int:
    return int(round(mib * MIB))


@dataclass
class Op:
    kind: str  # add, remove_oldest, clear, set_level
    value: int = 0


@dataclass
class SyntheticScenario:
    sample_id: str
    label: int
    label_name: str
    family: str
    mechanism: str
    params: dict[str, Any]
    times_s: np.ndarray
    target_bytes: np.ndarray  # retained bytes at each checkpoint (without base)
    base_bytes: int
    true_y: np.ndarray
    observed_y: np.ndarray
    anomaly_indices: list[int]
    ground_truth: list[dict[str, Any]]
    ops: list[list[Op]] = field(default_factory=list)
    java_source: str = ""


def _times(n: int, rng: np.random.Generator, t0_range=(80.0, 115.0), t_end_range=(1650.0, 1730.0)) -> np.ndarray:
    """Checkpoint timestamps (uniform spacing)."""
    t0 = float(rng.uniform(*t0_range))
    t1 = float(rng.uniform(*t_end_range))
    return np.linspace(t0, t1, n)


def _ops_from_targets(target: np.ndarray, *, allow_clear: bool = True, cap_bytes: int | None = None) -> list[list[Op]]:
    """Generate realistic add/remove ops producing target retained bytes."""
    ops_all: list[list[Op]] = []
    live: list[int] = []
    for v in target:
        v = int(v)
        cur = sum(live)
        ops: list[Op] = []
        if cap_bytes is not None:
            if v > 0:
                chunk = v if not live else max(0, v - cur)
                if not live:
                    live.append(v)
                    ops.append(Op("add", v))
                else:
                    # periodic cache fill: add new chunk and evict oldest to keep cap
                    if cur < v:
                        add_b = v - cur
                        live.append(add_b)
                        ops.append(Op("add", add_b))
                    elif cur > v:
                        # soft plateau micro-eviction: remove newest small chunk
                        diff = cur - v
                        if diff <= live[-1]:
                            live[-1] -= diff
                            ops.append(Op("add", -diff))  # negative adjustment handled? avoid
                        else:
                            while live and sum(live) > v:
                                rem = live.pop(0)
                                ops.append(Op("remove_oldest", 1))
                    else:
                        ops.append(Op("none"))
        else:
            if v >= cur:
                d = v - cur
                if d > 0:
                    live.append(d)
                    ops.append(Op("add", d))
                else:
                    ops.append(Op("none"))
            else:
                d = cur - v
                if allow_clear and d >= cur * 0.5:
                    live.clear()
                    ops.append(Op("clear"))
                    if v > 0:
                        live.append(v)
                        ops.append(Op("add", v))
                else:
                    while live and sum(live) > v:
                        if live[-1] <= cur - v:
                            cur -= live[-1]
                            live.pop()
                            ops.append(Op("remove_newest", 1))
                        else:
                            # reduce last chunk partially: emit remove_newest and add remainder
                            rem = live[-1] - (cur - v)
                            live[-1] = rem
                            ops.append(Op("remove_newest", 1))
                            ops.append(Op("add", rem))
                            cur = v
                    # ensure exact v
        # fix any negative adjust op usage by recompute simple exact if needed
        ops_all.append(ops)
    return ops_all


def _make_java(class_name: str, family: str, mechanism: str, base_bytes: int, ops: list[list[Op]]) -> str:
    lines = [
        f"// Proof program for synthetic scenario {class_name}",
        f"// Family: {family}. Mechanism: {mechanism}",
        "// The program models retained Java-heap chunks (sizes in bytes) and",
        "// prints retained MiB (base + live retained set) after each Full-GC checkpoint.",
        "import java.util.*;",
        "",
        f"public class {class_name} {{",
        f"    static final long BASE_BYTES = {base_bytes}L;",
        "    static final ArrayList<Long> live = new ArrayList<>();",
        "",
        "    static void add(long bytes) { if (bytes > 0) live.add(bytes); }",
        "    static void removeOldest(int n) { for (int i = 0; i < n && !live.isEmpty(); i++) live.remove(0); }",
        "    static void removeNewest(int n) { for (int i = 0; i < n && !live.isEmpty(); i++) live.remove(live.size() - 1); }",
        "    static void clearAll() { live.clear(); }",
        "    static long totalLive() { long s = 0; for (long b : live) s += b; return s; }",
        "    static void measure(int step) {",
        "        System.out.printf(Locale.ROOT, \"%d %.3f%n\", step, (BASE_BYTES + totalLive()) / 1048576.0);",
        "    }",
        "",
        "    public static void main(String[] args) {",
    ]
    for k, ops in enumerate(ops):
        lines.append(f"        // checkpoint {k}")
        for op in ops:
            if op.kind == "add":
                lines.append(f"        add({op.value}L);")
            elif op.kind == "remove_oldest":
                lines.append(f"        removeOldest({op.value});")
            elif op.kind == "remove_newest":
                lines.append(f"        removeNewest({op.value});")
            elif op.kind == "clear":
                lines.append("        clearAll();")
            elif op.kind == "set_level":
                lines.append("        clearAll();")
                if op.value > 0:
                    lines.append(f"        add({op.value}L);")
        lines.append(f"        measure({k});")
    lines.extend(["    }", "}", ""])
    return "\n".join(lines)


def _finish_scenario(
    sid: str,
    label: int,
    family: str,
    mechanism: str,
    params: dict[str, Any],
    times_s: np.ndarray,
    target_bytes: np.ndarray,
    base_bytes: int,
    rng: np.random.Generator,
    noise_mib: float,
    anomaly_indices: list[int] | None = None,
    observed_override: np.ndarray | None = None,
    ops: list[list[Op]] | None = None,
) -> SyntheticScenario:
    true_y = (base_bytes + target_bytes.astype(float)) / MIB
    if observed_override is not None:
        obs = observed_override.copy()
    else:
        obs = true_y + rng.normal(0.0, noise_mib, len(true_y))
        obs = np.maximum(obs, 0.2)
    return SyntheticScenario(
        sample_id=sid,
        label=label,
        label_name="leak" if label == 1 else "benign",
        family=family,
        mechanism=mechanism,
        params=params,
        times_s=times_s.astype(float),
        target_bytes=target_bytes.astype(np.int64),
        base_bytes=int(base_bytes),
        true_y=true_y,
        observed_y=obs,
        anomaly_indices=anomaly_indices or [],
        ground_truth=[],
        ops=ops or [],
        java_source="",
    )


def _add_gt(sc: SyntheticScenario, start: int, end: int, seg_type: str, slope: float, intercept: float, osc_low: float | None = None, osc_high: float | None = None) -> None:
    idx = np.arange(start, end)
    yy = sc.true_y[start:end]
    sc.ground_truth.append(
        {
            "start_idx": int(start),
            "end_idx": int(end),
            "segment_type": seg_type,
            "slope_mib_per_min": float(slope),
            "intercept_mib": float(intercept),
            "heap_start_true_mib": float(yy[0]),
            "heap_end_true_mib": float(yy[-1]),
            "heap_min_true_mib": float(np.min(yy)),
            "heap_max_true_mib": float(np.max(yy)),
            "heap_start_obs_mib": float(sc.observed_y[start]),
            "heap_end_obs_mib": float(sc.observed_y[end - 1]),
            "osc_low_mib": float(osc_low) if osc_low is not None else float("nan"),
            "osc_high_mib": float(osc_high) if osc_high is not None else float("nan"),
        }
    )


def _line_params(times_min: np.ndarray, y_true: np.ndarray) -> tuple[float, float]:
    X = np.c_[times_min, np.ones_like(times_min)]
    beta, *_ = np.linalg.lstsq(X, y_true, rcond=None)
    return float(beta[0]), float(beta[1])


# ---------------------------------------------------------------------------
# Family builders: each returns SyntheticScenario with ops + ground truth
# ---------------------------------------------------------------------------

def build_family(family: str, sid: str, r: int, rng: np.random.Generator) -> SyntheticScenario:
    label = 1 if family.startswith("leak_") else 0
    n = int(rng.integers(14, 17))
    times_s = _times(n, rng)
    t_min = times_s / 60.0
    base_mib = float(rng.uniform(4.2, 8.0))
    base_bytes = mib_to_bytes(base_mib)
    noise = float(rng.uniform(0.015, 0.09))
    ops: list[list[Op]] = []
    gt_specs: list[tuple[int, int, str, float | None]] = []  # (start,end,type,osc_low/high pair stored separately)
    anomaly_indices: list[int] = []

    if family == "leak_linear":
        slope_target = float(rng.uniform(0.35, 6.5))
        dt_med = float(np.median(np.diff(t_min)))
        step_mib = slope_target * dt_med
        steps = mib_to_bytes(step_mib)
        target = np.arange(1, n + 1, dtype=np.int64) * steps
        ops = [[Op("add", steps)] for _ in range(n)]
        gt_specs = [(0, n, "linear", slope_target)]
        params = {"slope_mib_per_min": slope_target, "step_mib": step_mib}
        sc = _finish_scenario(sid, label, family, "unbounded retained list grows by a fixed chunk each checkpoint", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_accelerating_piecewise":
        # 3 phases with increasing slope (exact piecewise linear, 3 segments)
        fracs = sorted(rng.uniform(0.2, 0.5, 2))
        b1 = max(3, int(round(n * 0.3)))
        b2 = max(b1 + 3, int(round(n * 0.65)))
        if n - b2 < 3:
            b2 = n - 3
        if b2 - b1 < 3:
            b1 = max(3, b2 - 3)
        slopes = [float(rng.uniform(0.4, 1.5)), float(rng.uniform(1.8, 3.5)), float(rng.uniform(4.0, 8.0))]
        dt_med = float(np.median(np.diff(t_min)))
        target = [0]
        cur = 0
        for k in range(n):
            seg = 0 if k < b1 else (1 if k < b2 else 2)
            cur += mib_to_bytes(slopes[seg] * dt_med)
            target.append(cur)
            ops.append([Op("add", mib_to_bytes(slopes[seg] * dt_med))])
        target = np.asarray(target[1:], dtype=np.int64)
        # base heap offset -> target accumulates relative; shift so first point realistic; already start at ~step
        gt_specs = [(0, b1, "linear", None), (b1, b2, "linear", None), (b2, n, "linear", None)]
        params = {"phase_boundaries_idx": [b1, b2], "phase_slopes_target": slopes}
        sc = _finish_scenario(sid, label, family, "retained chunks grow at increasing rate per phase (accelerating retention)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_decelerating_piecewise":
        b1 = max(4, int(round(n * 0.35)))
        b2 = max(b1 + 3, n - 4)
        if b2 >= n - 2:
            b2 = n - 3
            b1 = max(3, min(b1, b2 - 3))
        slopes = [float(rng.uniform(4.0, 8.0)), float(rng.uniform(1.8, 3.5)), float(rng.uniform(0.35, 1.2))]
        dt_med = float(np.median(np.diff(t_min)))
        target = []
        cur = 0
        for k in range(n):
            seg = 0 if k < b1 else (1 if k < b2 else 2)
            step = mib_to_bytes(slopes[seg] * dt_med)
            cur += step
            target.append(cur)
            ops.append([Op("add", step)])
        target = np.asarray(target, dtype=np.int64)
        gt_specs = [(0, b1, "linear", None), (b1, b2, "linear", None), (b2, n, "linear", None)]
        params = {"phase_boundaries_idx": [b1, b2], "phase_slopes_target": slopes}
        sc = _finish_scenario(sid, label, family, "retained chunks grow fast then slower but never released (decelerating leak)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_stepwise_batches":
        # 2 large retained batch additions separated by flat holds => 3 plateaus with jumps
        b1 = int(rng.integers(max(3, n // 4), max(4, n // 2 - 1)))
        b2 = int(rng.integers(b1 + 3, n - 2)) if n - (b1 + 3) >= 3 else n - 3
        if b2 - b1 < 3:
            b1 = max(3, b2 - 3)
        jump1 = float(rng.uniform(15.0, 50.0))
        jump2 = float(rng.uniform(10.0, 45.0))
        target = np.zeros(n, dtype=np.int64)
        for k in range(n):
            if k >= b1:
                target[k] += mib_to_bytes(jump1)
            if k >= b2:
                target[k] += mib_to_bytes(jump2)
            if k == 0:
                ops.append([Op("add", mib_to_bytes(rng.uniform(0.5, 2.0)))])
                target[k] += mib_to_bytes(0.0)
        # rebuild ops simply as set-level adds at jumps
        ops = []
        cur = 0
        # small initial working buffer
        init = mib_to_bytes(1.0)
        ops.append([Op("add", init)])
        cur = init
        for k in range(1, n):
            o: list[Op] = []
            if k == b1:
                cur += mib_to_bytes(jump1)
                o.append(Op("add", mib_to_bytes(jump1)))
            if k == b2:
                cur += mib_to_bytes(jump2)
                o.append(Op("add", mib_to_bytes(jump2)))
            if not o:
                o.append(Op("none"))
            ops.append(o)
        target = np.asarray([sum(op.value for op in o if op.kind == "add") for o in ops], dtype=np.int64)
        # cumulative target
        target = np.cumsum([sum(op.value for op in o if op.kind == "add") for o in ops])
        # fix ops for later steps: each step's add only delta; above loop adds only at jumps so target cumulative works
        gt_specs = [(0, b1, "plateau", None), (b1, b2, "plateau", None), (b2, n, "plateau", None)]
        params = {"batch_jump_indices": [b1, b2], "jump_mib": [jump1, jump2]}
        sc = _finish_scenario(sid, label, family, "retained batches added at schedule (plateaus separated by upward jumps)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_delayed":
        delay = int(rng.integers(4, max(5, n - 8)))
        delay = min(delay, n - 4)
        slope_target = float(rng.uniform(0.5, 4.5))
        dt_med = float(np.median(np.diff(t_min)))
        step = mib_to_bytes(slope_target * dt_med)
        target = np.zeros(n, dtype=np.int64)
        ops = []
        cur = 0
        for k in range(n):
            if k >= delay:
                cur += step
                ops.append([Op("add", step)])
            else:
                ops.append([Op("none")])
            target[k] = cur
        gt_specs = [(0, delay, "plateau", None), (delay, n, "linear", None)]
        params = {"delay_steps": delay, "slope_mib_per_min": slope_target}
        sc = _finish_scenario(sid, label, family, "stable working set then retention begins after delay", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_multiphase":
        # 3 phases: flat -> linear -> steeper linear (or linear rates)
        b1 = max(3, int(round(n * rng.uniform(0.22, 0.35))))
        b2 = max(b1 + 3, int(round(n * rng.uniform(0.6, 0.75))))
        if n - b2 < 3:
            b2 = n - 3
        if b2 - b1 < 3:
            b1 = max(3, b2 - 3)
        r1 = 0.0 if r < 3 else float(rng.uniform(0.4, 1.5))
        r2 = float(rng.uniform(1.4, 3.5))
        r3 = float(rng.uniform(3.5, 7.0))
        rates = [r1, r2, r3]
        dt_med = float(np.median(np.diff(t_min)))
        cur = 0
        target = []
        ops = []
        for k in range(n):
            seg = 0 if k < b1 else (1 if k < b2 else 2)
            st = mib_to_bytes(rates[seg] * dt_med)
            cur += st
            target.append(cur)
            ops.append([Op("add", st)] if st > 0 else [Op("none")])
        target = np.asarray(target, dtype=np.int64)
        gt_specs = [(0, b1, "plateau" if r1 == 0 else "linear", None), (b1, b2, "linear", None), (b2, n, "linear", None)]
        params = {"phase_boundaries_idx": [b1, b2], "phase_slopes_target": rates}
        sc = _finish_scenario(sid, label, family, "three-phase retention: optional plateau then two increasing rates", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_sawtooth_net":
        # cycles of ramp accumulation + partial release, net positive
        cycle_len = int(rng.integers(4, 6))
        cycles = max(2, n // cycle_len)
        n = cycles * cycle_len + int(rng.integers(0, 2))
        times_s = _times(n, rng)
        t_min = times_s / 60.0
        dt_med = float(np.median(np.diff(t_min)))
        ramp_slope = float(rng.uniform(1.5, 4.0))
        retain_frac = float(rng.uniform(0.25, 0.5))
        step = mib_to_bytes(ramp_slope * dt_med)
        ops = []
        target = []
        cur = 0
        for k in range(n):
            in_cycle = k % cycle_len
            if in_cycle == cycle_len - 1 and k != n - 1:
                # partial release of accumulated cycle chunks
                cur = int(cur * retain_frac)
                ops.append([Op("set_level", cur)])
            else:
                cur += step
                ops.append([Op("add", step)])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        # reset points occur at indices cycle_len-1, 2*cycle_len-1, ...;
        # each reset low point starts the next linear ramp
        bounds = [0]
        for k in range(1, n):
            if k % cycle_len == cycle_len - 1:
                bounds.append(k)
        bounds.append(n)
        for a, b in zip(bounds[:-1], bounds[1:]):
            if b - a >= 2:
                gt_specs.append((a, b, "linear", None))
        params = {"cycle_len_points": cycle_len, "ramp_slope_target": ramp_slope, "retain_frac": retain_frac}
        sc = _finish_scenario(sid, label, family, "sawtooth leak: ramp then partial release retaining a growing fraction", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_bursty_steps":
        # repeated bursts: flat then jump at burst indices (monotone retained batches)
        n_bursts = max(2, min(3, n // 5))
        # choose well-spaced burst indices with >=3 points per plateau
        max_k = n // 3 - 1
        if max_k >= n_bursts:
            picks = np.linspace(1, max_k, n_bursts)
            burst_points = sorted({int(round(3 + p * 0)) for p in []})
            # place bursts at multiples of ~n/(n_bursts+1), ensuring >=3 spacing
            burst_points = []
            for b in range(1, n_bursts + 1):
                k = int(round(b * n / (n_bursts + 1)))
                if k >= 3 and n - k >= 3 and (not burst_points or k - burst_points[-1] >= 3):
                    burst_points.append(k)
        else:
            burst_points = [3, n - 3] if n >= 8 else []
        jump = float(rng.uniform(8.0, 30.0))
        cur = 0
        target = []
        ops = []
        prev_was_jump = False
        for k in range(n):
            if k in burst_points:
                cur += mib_to_bytes(jump)
                ops.append([Op("add", mib_to_bytes(jump))])
            else:
                ops.append([Op("none")])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        bounds = [0] + burst_points + [n]
        # make contiguous non-overlapping segments (merge bursts too close <3)
        clean_bounds = [0]
        for b in burst_points:
            if b - clean_bounds[-1] >= 3:
                clean_bounds.append(b)
        if n - clean_bounds[-1] < 3 and len(clean_bounds) > 1:
            clean_bounds.pop()
        clean_bounds.append(n)
        gt_specs = [(a, b, "plateau", None) for a, b in zip(clean_bounds[:-1], clean_bounds[1:])]
        params = {"burst_indices": burst_points, "jump_mib": jump}
        sc = _finish_scenario(sid, label, family, "bursty retention: retained batches arrive in bursts and stay live (monotone climb)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "leak_with_outliers":
        # piecewise linear leak (2 phases) + temporary retained spikes at selected checkpoints
        b1 = max(4, int(round(n * 0.45)))
        b2 = n
        slopes = [float(rng.uniform(0.6, 2.0)), float(rng.uniform(1.8, 4.0))]
        dt_med = float(np.median(np.diff(t_min)))
        ops = []
        target = []
        cur = 0
        for k in range(n):
            sl = slopes[0] if k < b1 else slopes[1]
            st = mib_to_bytes(sl * dt_med)
            cur += st
            ops.append([Op("add", st)])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        spike_idx = sorted(rng.choice(np.arange(2, n - 2), size=int(rng.integers(1, 3)), replace=False).tolist())
        anomaly_indices = [int(i) for i in spike_idx]
        gt_specs = [(0, b1, "linear", None), (b1, n, "linear", None)]
        params = {"phase_boundaries_idx": [b1], "phase_slopes_target": slopes, "spike_indices": spike_idx}
        sc = _finish_scenario(sid, label, family, "linear leak with temporary retained spikes released at next checkpoint", params, times_s, target, base_bytes, rng, noise, anomaly_indices=anomaly_indices, ops=ops)

    elif family == "leak_exponential_saturation":
        # concave monotone growth: faster then slower in 3 piecewise-linear phases
        b1 = max(3, n // 3)
        b2 = max(b1 + 3, n - 4)
        if b2 >= n - 2:
            b2 = n - 3
            b1 = max(3, min(b1, b2 - 3))
        slopes = [float(rng.uniform(5.0, 9.0)), float(rng.uniform(2.0, 4.0)), float(rng.uniform(0.4, 1.2))]
        dt_med = float(np.median(np.diff(t_min)))
        cur = 0
        target = []
        ops = []
        for k in range(n):
            seg = 0 if k < b1 else (1 if k < b2 else 2)
            st = mib_to_bytes(slopes[seg] * dt_med)
            cur += st
            target.append(cur)
            ops.append([Op("add", st)])
        target = np.asarray(target, dtype=np.int64)
        gt_specs = [(0, b1, "linear", None), (b1, b2, "linear", None), (b2, n, "linear", None)]
        params = {"phase_boundaries_idx": [b1, b2], "phase_slopes_target": slopes}
        sc = _finish_scenario(sid, label, family, "retention continues but decelerates (geometric-like leak, simulated as decelerating phases)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_stable_jitter":
        # stable working set with a tiny monotone drift; observed scatter around
        # the straight behavior line is added later (segment dispersion cloud)
        base_mib = float(rng.uniform(5.0, 140.0))
        base_bytes = mib_to_bytes(base_mib)
        slope = float(rng.uniform(-0.06, 0.12))
        offset_mib = float(rng.uniform(0.3, 1.2))
        dt_med = float(np.median(np.diff(t_min)))
        target_mib = np.maximum(0.05, offset_mib + slope * (t_min - t_min[0]))
        target = np.array([mib_to_bytes(v) for v in target_mib], dtype=np.int64)
        ops = [[Op("set_level", int(v))] for v in target]
        gt_specs = [(0, n, "plateau", None)]
        params = {"baseline_target_mib": float(np.mean(target_mib)), "stable_drift_slope_mib_per_min": slope,
                  "baseline_mib": base_mib}
        sc = _finish_scenario(sid, label, family, "bounded stable working set with tiny drift; observations scatter around the line", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_warmup_then_stable":
        w = int(rng.integers(3, max(4, n - 5)))
        w = min(w, n - 4)
        ramp_slope = float(rng.uniform(2.0, 12.0))
        dt_med = float(np.median(np.diff(t_min)))
        target = []
        ops = []
        cur = 0
        for k in range(n):
            if k < w:
                st = mib_to_bytes(ramp_slope * dt_med)
                cur += st
                ops.append([Op("add", st)])
            else:
                ops.append([Op("none")])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        gt_specs = [(0, w, "linear", None), (w, n, "plateau", None)]
        params = {"warmup_steps": w, "ramp_slope_target": ramp_slope}
        sc = _finish_scenario(sid, label, family, "JIT/classload warm-up fills a working set then remains flat", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_bounded_cache_fill_plateau":
        fill_slope = float(rng.uniform(5.0, 35.0))
        dt_med = float(np.median(np.diff(t_min)))
        reach = int(rng.integers(4, max(5, n - 3)))
        step = mib_to_bytes(fill_slope * dt_med)
        cap_bytes = int(reach * step)
        cap_mib = cap_bytes / MIB
        ops = []
        target = []
        cur = 0
        for k in range(n):
            if cur < cap_bytes:
                st = min(step, cap_bytes - cur)
                cur += st
                ops.append([Op("add", st)])
            else:
                ops.append([Op("none")])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        gt_specs = [(0, reach, "linear", None), (reach, n, "plateau", None)]
        params = {"cap_mib": cap_mib, "fill_slope_target": fill_slope, "reach_idx": reach}
        sc = _finish_scenario(sid, label, family, "LRU cache fills to capacity then evicts old entries (plateau)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_fill_plateau_release":
        b1 = int(rng.integers(3, max(4, n // 2)))
        b2 = int(rng.integers(b1 + 3, n - 2)) if n - (b1 + 3) >= 3 else n - 3
        if b2 - b1 < 3:
            b1 = max(3, b2 - 3)
        fill_slope = float(rng.uniform(8.0, 25.0))
        low_level = float(rng.uniform(0.3, 2.0))
        dt_med = float(np.median(np.diff(t_min)))
        cur = 0
        ops = []
        target = []
        for k in range(n):
            if k < b1:
                st = mib_to_bytes(fill_slope * dt_med)
                cur += st
                ops.append([Op("add", st)])
            elif k < b2:
                ops.append([Op("none")])
            elif k == b2:
                cur = mib_to_bytes(low_level)
                ops.append([Op("set_level", cur)])
            else:
                ops.append([Op("none")])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        gt_specs = [(0, b1, "linear", None), (b1, b2, "plateau", None), (b2, n, "plateau", None)]
        params = {"boundaries_idx": [b1, b2], "fill_slope_target": fill_slope, "released_level_mib": low_level}
        sc = _finish_scenario(sid, label, family, "bounded structure fills, holds, then explicit release drops heap to low plateau", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_periodic_working_set":
        # alternating low/high plateaus with 3-5 segments, each >=3 points
        n = int(rng.integers(15, 19))
        times_s = _times(n, rng)
        t_min = times_s / 60.0
        seg_len = max(3, n // 4)
        high_mib = float(rng.uniform(25.0, 110.0))
        low_mib = float(rng.uniform(0.3, 2.0))
        # ensure >=3 points per plateau; segments alternate low/high
        bounds = [0]
        remaining = n
        while remaining > 3:
            step_len = min(seg_len, remaining)
            if remaining - step_len < 3:
                step_len = remaining
            bounds.append(bounds[-1] + step_len)
            remaining -= step_len
        if len(bounds) < 3:
            bounds = [0, max(3, n // 2), n]
        ops = []
        target = []
        state_high = False
        for k in range(n):
            seg_i = max(i for i in range(len(bounds) - 1) if bounds[i] <= k)
            high = (seg_i % 2 == 1) if len(bounds) > 2 else False
            lvl = high_mib if high else low_mib
            if k == 0 or abs((target[-1] if target else -1) - mib_to_bytes(lvl)) > 1:
                ops.append([Op("set_level", mib_to_bytes(lvl))])
            else:
                ops.append([Op("none")])
            target.append(mib_to_bytes(lvl))
        target = np.asarray(target, dtype=np.int64)
        for a, b in zip(bounds[:-1], bounds[1:]):
            high = (max(i for i in range(len(bounds) - 1) if bounds[i] <= a) % 2 == 1)
            gt_specs.append((a, b, "plateau", None))
        params = {"plateau_boundaries_idx": bounds, "high_level_mib": high_mib, "low_level_mib": low_mib}
        sc = _finish_scenario(sid, label, family, "periodic working-set bursts load and clear a bounded buffer set (rectangular pulse plateaus)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_sawtooth_batch_clear":
        cycle_len = int(rng.integers(4, 7))
        cycles = max(2, n // cycle_len)
        n = cycles * cycle_len
        times_s = _times(n, rng)
        t_min = times_s / 60.0
        dt_med = float(np.median(np.diff(t_min)))
        slope = float(rng.uniform(3.0, 12.0))
        step = mib_to_bytes(slope * dt_med)
        reset_level = float(rng.uniform(0.2, 1.0))
        ops = []
        target = []
        cur = 0
        clean_bounds = []
        for k in range(n):
            if k % cycle_len == 0 and k > 0:
                cur = mib_to_bytes(reset_level)
                ops.append([Op("set_level", cur)])
                clean_bounds.append(k)
            else:
                cur += step
                ops.append([Op("add", step)])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        clean_bounds = [0] + clean_bounds + [n]
        gt_specs = [(a, b, "linear", None) for a, b in zip(clean_bounds[:-1], clean_bounds[1:])]
        params = {"cycle_len_points": cycle_len, "ramp_slope_target": slope, "reset_level_mib": reset_level}
        sc = _finish_scenario(sid, label, family, "batch pipeline accumulates items linearly then clears the batch at cycle boundary", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_temp_spike_release":
        # low baseline plateau, ramp up to high transient, hold, drop, low plateau -> 3-4 segments
        n = int(rng.integers(15, 18))
        times_s = _times(n, rng)
        t_min = times_s / 60.0
        b1 = 3
        b2 = max(b1 + 3, n // 2 + 1)
        b3 = max(b2 + 3, n - 4)
        if b3 >= n - 2:
            b3 = n - 3
            b2 = max(b1 + 3, min(b2, b3 - 3))
        high_mib = float(rng.uniform(80.0, 220.0))
        low_mib = float(rng.uniform(0.3, 1.5))
        # 3 segments: baseline plateau, spike plateau, baseline plateau (or ramp up then drop)
        n2 = n
        b2 = max(3, min(n2 - 3, int(round(n2 * rng.uniform(0.45, 0.6)))))
        b1 = max(3, min(b2 - 3, int(round(n2 * 0.2))))
        target = np.zeros(n2, dtype=np.int64)
        ops = []
        for k in range(n2):
            if k < b1:
                lvl = low_mib
            elif k < b2:
                lvl = high_mib
            else:
                lvl = low_mib
            if k == 0 or lvl != (low_mib if (k - 1) < b1 or (k - 1) >= b2 else high_mib):
                ops.append([Op("set_level", mib_to_bytes(lvl))])
            else:
                ops.append([Op("none")])
            target[k] = mib_to_bytes(lvl)
        gt_specs = [(0, b1, "plateau", None), (b1, b2, "plateau", None), (b2, n2, "plateau", None)]
        params = {"boundaries_idx": [b1, b2], "high_mib": high_mib, "low_mib": low_mib}
        sc = _finish_scenario(sid, label, family, "temporary large allocation (report/spike) held for a bounded period then released", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_load_step_plateaus":
        n = int(rng.integers(14, 17))
        times_s = _times(n, rng)
        t_min = times_s / 60.0
        b1 = int(rng.integers(4, max(5, n - 7)))
        b1 = min(b1, n - 6)
        b2 = int(rng.integers(b1 + 3, n - 2)) if n - (b1 + 3) >= 3 else n - 3
        if b2 - b1 < 3:
            b1 = max(3, b2 - 3)
        l1 = float(rng.uniform(10.0, 40.0))
        l2 = float(rng.uniform(45.0, 130.0))
        l3 = float(rng.uniform(8.0, 35.0)) if rng.random() < 0.6 else l1
        levels = [l1, l2, l3]
        target = np.zeros(n, dtype=np.int64)
        ops = []
        prev_seg = -1
        for k in range(n):
            seg = 0 if k < b1 else (1 if k < b2 else 2)
            lvl = levels[seg]
            target[k] = mib_to_bytes(lvl)
            if seg != prev_seg:
                ops.append([Op("set_level", target[k])])
                prev_seg = seg
            else:
                ops.append([Op("none")])
        gt_specs = [(0, b1, "plateau", None), (b1, b2, "plateau", None), (b2, n, "plateau", None)]
        params = {"boundaries_idx": [b1, b2], "levels_mib": levels}
        sc = _finish_scenario(sid, label, family, "load change resizes a long-lived working pool (step to higher/lower plateau)", params, times_s, target, base_bytes, rng, noise, ops=ops)

    elif family == "benign_oscillation_plateau":
        # alternating high/low around constant centre (churn), 20-30 checkpoints
        n = int(rng.integers(20, 31))
        times_s = _times(n, rng, t0_range=(50, 100), t_end_range=(1550, 1730))
        center = float(rng.uniform(25.0, 140.0))
        amp = float(rng.uniform(4.0, 25.0))
        lo = max(0.5, center - amp)
        hi = center + amp
        target = np.array([mib_to_bytes(hi if k % 2 == 0 else lo) for k in range(n)], dtype=np.int64)
        ops = [[Op("set_level", int(target[k]))] for k in range(n)]
        gt_specs = [(0, n, "oscillation_plateau", None)]
        params = {"center_mib": center, "amplitude_mib": amp, "low_mib": lo, "high_mib": hi}
        sc = _finish_scenario(
            sid, label, family,
            "bounded churn alternates retained fragments between low and high states around a fixed plateau centre",
            params, times_s, target, 0, rng, noise * 0.5, ops=ops,
        )
        # target already includes centre; base=0; ensure true values ~centre
        # ground truth osc interval stored separately below

    elif family == "benign_bounded_cache_outliers":
        # bounded cache fill->plateau + occasional temporary spikes (outliers)
        fill_slope = float(rng.uniform(8.0, 25.0))
        dt_med = float(np.median(np.diff(t_min)))
        reach = int(rng.integers(4, max(5, n - 4)))
        step = mib_to_bytes(fill_slope * dt_med)
        cap_bytes = int(reach * step)
        cap_mib = cap_bytes / MIB
        cur = 0
        target = []
        ops = []
        for k in range(n):
            if cur < cap_bytes:
                st = min(step, cap_bytes - cur)
                cur += st
                ops.append([Op("add", st)])
            else:
                ops.append([Op("none")])
            target.append(cur)
        target = np.asarray(target, dtype=np.int64)
        spike_idx = sorted(rng.choice(np.arange(2, n - 2), size=int(rng.integers(1, 3)), replace=False).tolist())
        gt_specs = [(0, reach, "linear", None), (reach, n, "plateau", None)]
        params = {"cap_mib": cap_mib, "fill_slope_target": fill_slope, "spike_indices": spike_idx}
        sc = _finish_scenario(sid, label, family, "bounded cache fills and plateaus; occasional temporary objects cause isolated measurement spikes", params, times_s, target, base_bytes, rng, noise, anomaly_indices=spike_idx, ops=ops)

    else:
        raise ValueError(f"Unknown synthetic family: {family}")

    # ------------------------------------------------------------------
    # Observation dispersion around the true piecewise-linear behaviour:
    # every segment receives its own scatter level (points on both sides of
    # the line, left/right due to irregular timestamps), plus isolated spikes
    # for outlier families.  This is the measurement cloud around the program.
    # ------------------------------------------------------------------
    true_y = sc.true_y.astype(float)
    n_pts = len(true_y)
    q05, q95 = np.quantile(true_y, [0.05, 0.95])
    global_span = float(q95 - q05)
    median_level = float(np.median(np.abs(true_y)))
    base_sigma = float(max(0.20, 0.03 * global_span, 0.015 * median_level))
    obs = true_y.copy()
    sigmas: list[float] = []
    if not gt_specs:
        gt_specs = [(0, n_pts, "plateau", None)]
    # sort/normalize specs to cover window without gaps
    norm_specs = []
    cursor = 0
    for a, b, typ, extra in gt_specs:
        a = max(cursor, int(a))
        b = int(min(n_pts, b))
        if b <= a:
            continue
        norm_specs.append((a, b, typ, extra))
        cursor = b
    if cursor < n_pts:
        if norm_specs:
            a0, _, t0_, x0 = norm_specs[-1]
            norm_specs[-1] = (a0, n_pts, t0_, x0)
        else:
            norm_specs = [(0, n_pts, "plateau", None)]
    if norm_specs and norm_specs[0][0] > 0:
        a0, b0, t0_, x0 = norm_specs[0]
        norm_specs[0] = (0, b0, t0_, x0)
    for si, (a, b, typ, _) in enumerate(norm_specs):
        factor = float(rng.uniform(0.30, 1.90))
        if family == "benign_oscillation_plateau":
            sigma = max(0.02, base_sigma * 0.22 * factor)
        else:
            sigma = max(0.02, base_sigma * factor)
        seg_noise = rng.normal(0.0, sigma, b - a)
        seg_noise -= float(np.mean(seg_noise))  # symmetric scatter: both sides of line
        obs[a:b] += seg_noise
        sigmas.append(float(sigma))
    for i in sc.anomaly_indices:
        if 0 <= int(i) < n_pts:
            obs[int(i)] += float(rng.uniform(12.0, 40.0))
    obs = np.maximum(obs, 0.2)
    sc.observed_y = obs
    sc.params["dispersion_sigmas_mib"] = sigmas
    sc.params["observation_scatter"] = "segment-specific Gaussian scatter around the program line; symmetric (both sides) + irregular timestamps"

    # compute ground truth slopes/intercepts from true values for each specified range
    sc.ground_truth = []
    if family == "benign_oscillation_plateau":
        params = sc.params
        low, high = params["low_mib"], params["high_mib"]
        center = 0.5 * (low + high)
        _add_gt(sc, 0, len(sc.true_y), "oscillation_plateau", 0.0, center, low, high)
    else:
        for start, end, typ, extra in gt_specs:
            start = int(max(0, min(len(sc.true_y) - 1, start)))
            end = int(max(start + 1, min(len(sc.true_y), end)))
            yy = sc.true_y[start:end]
            tt = sc.times_s[start:end] / 60.0
            if len(yy) >= 2 and typ != "plateau":
                slope, intercept = _line_params(tt, yy)
            else:
                slope, intercept = 0.0, float(np.mean(yy))
            _add_gt(sc, start, end, typ, slope, intercept)
    # ensure java source; class/file name includes label (leak/benign)
    sc.java_source = _make_java(f"{sid}_{sc.label_name}", family, sc.mechanism, sc.base_bytes, sc.ops)
    return sc


FAMILY_COUNTS = {
    # leaks (100)
    "leak_linear": 15,
    "leak_accelerating_piecewise": 12,
    "leak_decelerating_piecewise": 8,
    "leak_stepwise_batches": 10,
    "leak_delayed": 10,
    "leak_multiphase": 10,
    "leak_sawtooth_net": 10,
    "leak_bursty_steps": 8,
    "leak_with_outliers": 10,
    "leak_exponential_saturation": 7,
    # benign (100)
    "benign_stable_jitter": 15,
    "benign_warmup_then_stable": 10,
    "benign_bounded_cache_fill_plateau": 12,
    "benign_fill_plateau_release": 8,
    "benign_periodic_working_set": 10,
    "benign_sawtooth_batch_clear": 10,
    "benign_temp_spike_release": 8,
    "benign_load_step_plateaus": 8,
    "benign_oscillation_plateau": 9,
    "benign_bounded_cache_outliers": 10,
}


def generate_synthetic_corpus(seed: int = 20261217) -> list[SyntheticScenario]:
    rng = np.random.default_rng(seed)
    scenarios: list[SyntheticScenario] = []
    idx = 0
    for family, count in FAMILY_COUNTS.items():
        for r in range(count):
            idx += 1
            sid = f"SYN_{idx:04d}"
            sc = build_family(family, sid, r, rng)
            scenarios.append(sc)
    return scenarios


def scenarios_to_frames(scenarios: list[SyntheticScenario]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    manifest_rows = []
    series_rows = []
    gt_rows = []
    for sc in scenarios:
        file_stem = f"{sc.sample_id}_{sc.label_name}"
        manifest_rows.append(
            {
                "sample_id": sc.sample_id,
                "file_stem": file_stem,
                "label": sc.label,
                "label_name": sc.label_name,
                "family": sc.family,
                "mechanism": sc.mechanism,
                "n_points": len(sc.times_s),
                "window_duration_s": 1800.0,
                "base_heap_mib": sc.base_bytes / MIB,
                "heap_start_mib": float(sc.observed_y[0]),
                "heap_end_mib": float(sc.observed_y[-1]),
                "heap_true_start_mib": float(sc.true_y[0]),
                "heap_true_end_mib": float(sc.true_y[-1]),
                "n_ground_truth_segments": len(sc.ground_truth),
                "anomaly_indices": ";".join(str(i) for i in sc.anomaly_indices),
                "params_json": str(sc.params).replace("'", '"'),
                "proof_java_file": f"Proof/java/{file_stem}.java",
                "image_file": f"reports/figures/phase2/segmentation/synthetic/{file_stem}.png",
            }
        )
        for i, (t, ytrue, yobs) in enumerate(zip(sc.times_s, sc.true_y, sc.observed_y)):
            series_rows.append(
                {
                    "sample_id": sc.sample_id,
                    "point_index": i,
                    "t_rel_s": float(t),
                    "t_rel_min": float(t / 60.0),
                    "heap_true_mib": float(ytrue),
                    "heap_mib": float(yobs),
                }
            )
        for gi, g in enumerate(sc.ground_truth):
            gt_rows.append({"sample_id": sc.sample_id, "gt_segment_index": gi, **g})
    return pd.DataFrame(manifest_rows), pd.DataFrame(series_rows), pd.DataFrame(gt_rows)
