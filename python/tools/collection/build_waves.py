#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build 12 balanced waves (11x13 + 1x7) for the extended corpus
a_bullet_load_matched_extended_20261223.

Balancing fields: domain, label, load_band, group, scenario_type, variant.
Also tracks "thread-leak" scenarios (ExtThreadsLeak*, ExtThreadsHeapLeak*,
ExtCrossDomainLeak* with threads in domain) with a hard cap of <=4 per wave
(39 thread-leak scenarios over 12 waves cannot fit in <=3 everywhere; the
local search produces three waves of 4 and nine waves of 3, while balancing
approx. expected live-thread weights across waves).
"""
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                      # .../доказательство
OUT = HERE                                  # runs/collection_absth_ext_20261223
MANIFEST = ROOT / "a_bullet_load_matched_extended_20261223" / "manifest.json"
CORPUS_ID = "a_bullet_load_matched_extended_20261223"
SEED = 20261223
WAVE_PREFIX = "col_absth_ext_20261223"
BASE_PORT_START = 34600
BASE_PORT_STEP = 20
CAPS = [13] * 11 + [7]
FIELDS = ("domain", "label_name", "load_band", "group", "scenario_type", "variant")
MAX_THREAD_LEAK_PER_WAVE = 4


def is_thread_leak(s):
    if s["group"] in ("threads_leak", "threads_heap_leak"):
        return True
    if s["group"] == "cross_domain_leak" and "threads" in s["domain"].split(";"):
        return True
    return False


def thread_weight_est(s):
    """Approximate number of extra live threads created over 1800 s."""
    p = s.get("params", {})
    mean_rps = float(p.get("target_mean_rps", 0.0))
    every_n = max(1.0, float(p.get("everyNRequests", 1)))
    events = mean_rps * 1800.0 / every_n
    if s["group"] == "threads_leak":
        per = float(p.get("threadsPerPool", p.get("threadsPerGroup", 1)))
        cap = float(p.get("maxThreads", 800))
        return round(min(cap, events * per), 1)
    if s["group"] == "threads_heap_leak":
        per = float(p.get("poolThreadsPerEvent", p.get("poolThreads", 1)))
        return round(events * per, 1)
    if s["group"] == "cross_domain_leak" and "threads" in s["domain"].split(";"):
        per = float(p.get("threadsPerClient", 1))
        if s["variant"] == "HttpClientAndThreadsLeak":
            # one explicit executor worker + one HttpClient selector thread
            per += 1.0
        return round(events * per, 1)
    return 0.0


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    scenarios = manifest["scenarios"]
    assert len(scenarios) == 150
    for s in scenarios:
        s["_thread_leak"] = is_thread_leak(s)
        s["_thread_weight"] = thread_weight_est(s)
        s["_variant_total"] = None
    tl_total = sum(1 for s in scenarios if s["_thread_leak"])
    tw_total = sum(s["_thread_weight"] for s in scenarios)
    assert tl_total == 39, tl_total

    rng = random.Random(SEED)
    N = len(scenarios)
    totals = {f: Counter(str(s[f]) for s in scenarios) for f in FIELDS}

    # Initial assignment: shuffle, thread-leak scenarios first, greedy least-penalty
    # bin with free capacity.
    order = list(scenarios)
    rng.shuffle(order)
    order.sort(key=lambda s: (0 if s["_thread_leak"] else 1, -s["_thread_weight"]))
    bins = [[] for _ in CAPS]
    counts = [defaultdict(Counter) for _ in CAPS]
    tw_sum = [0.0 for _ in CAPS]
    tl_cnt = [0 for _ in CAPS]

    def field_contrib(w, f, v):
        t = totals[f].get(v, 0)
        if not t:
            return 0.0
        ideal = len(bins[w]) * t / N
        d = counts[w][f].get(v, 0) - ideal
        return d * d / max(ideal, 0.25)

    def target_tl(w):
        return 3.0

    def tl_contrib(w):
        tl = tl_cnt[w]
        p = 500.0 * (tl - target_tl(w)) ** 2
        if tl > MAX_THREAD_LEAK_PER_WAVE:
            p += 1_000_000.0 * (tl - MAX_THREAD_LEAK_PER_WAVE) ** 2
        return p

    def tw_contrib(w):
        ideal = len(bins[w]) * tw_total / N
        return 0.00003 * (tw_sum[w] - ideal) ** 2

    def wave_penalty(w):
        p = 0.0
        for f in FIELDS:
            for v, t in totals[f].items():
                ideal = len(bins[w]) * t / N
                d = counts[w][f].get(v, 0) - ideal
                p += d * d / max(ideal, 0.25)
        p += tl_contrib(w) + tw_contrib(w)
        return p

    for s in order:
        best = None
        best_score = None
        for w in range(len(bins)):
            if len(bins[w]) >= CAPS[w]:
                continue
            # score delta of hypothetical insertion in bin w
            n_after = len(bins[w]) + 1
            score = 0.0
            for f in FIELDS:
                v = str(s[f])
                t = totals[f][v]
                ideal_before = len(bins[w]) * t / N
                ideal_after = n_after * t / N
                c = counts[w][f].get(v, 0)
                d_after = (c + 1) - ideal_after
                # contribution only for changed value plus rough others ignored
                score += d_after * d_after / max(ideal_after, 0.25)
                # small term to prefer balancing size? sizes fixed caps
            tl_after = tl_cnt[w] + (1 if s["_thread_leak"] else 0)
            if tl_after > MAX_THREAD_LEAK_PER_WAVE:
                score += 1e9
            target = 3.0
            score += 500.0 * (tl_after - target) ** 2
            tw_after = tw_sum[w] + s["_thread_weight"]
            score += 0.00003 * (tw_after - n_after * tw_total / N) ** 2
            # prefer partially filled bins early only to fill uneven caps sensibly
            score += 0.0001 * (CAPS[w] - n_after)
            if best_score is None or score < best_score:
                best_score = score
                best = w
        bins[best].append(s)
        for f in FIELDS:
            counts[best][f][str(s[f])] += 1
        tl_cnt[best] += 1 if s["_thread_leak"] else 0
        tw_sum[best] += s["_thread_weight"]

    assert all(len(bins[w]) == CAPS[w] for w in range(12))

    # Local search with incremental penalty changes.
    penalties = [wave_penalty(w) for w in range(12)]
    accepted = 0
    iterations = 180000
    for _ in range(iterations):
        w1 = rng.randrange(12)
        w2 = rng.randrange(12)
        if w1 == w2 or not bins[w1] or not bins[w2]:
            continue
        i = rng.randrange(len(bins[w1]))
        j = rng.randrange(len(bins[w2]))
        s1 = bins[w1][i]
        s2 = bins[w2][j]
        if s1 is s2:
            continue
        same_fields = all(str(s1[f]) == str(s2[f]) for f in FIELDS)
        if same_fields and s1["_thread_leak"] == s2["_thread_leak"]:
            continue
        before = penalties[w1] + penalties[w2]

        # collect affected values per field in both waves
        affected = {}
        for f in FIELDS:
            v1, v2 = str(s1[f]), str(s2[f])
            if v1 == v2:
                continue
            affected[(w1, f)] = {v1, v2}
            affected[(w2, f)] = {v1, v2}
        # save old contributions
        old = {}
        for (w, f), vals in affected.items():
            for v in vals:
                old[(w, f, v)] = field_contrib(w, f, v)
        tl_before = tl_contrib(w1) + tl_contrib(w2) + tw_contrib(w1) + tw_contrib(w2)

        # apply
        bins[w1][i], bins[w2][j] = s2, s1
        for f in FIELDS:
            v1, v2 = str(s1[f]), str(s2[f])
            if v1 == v2:
                continue
            counts[w1][f][v1] -= 1
            counts[w1][f][v2] += 1
            counts[w2][f][v2] -= 1
            counts[w2][f][v1] += 1
        tl_cnt[w1] += (1 if s2["_thread_leak"] else 0) - (1 if s1["_thread_leak"] else 0)
        tl_cnt[w2] += (1 if s1["_thread_leak"] else 0) - (1 if s2["_thread_leak"] else 0)
        tw_sum[w1] += s2["_thread_weight"] - s1["_thread_weight"]
        tw_sum[w2] += s1["_thread_weight"] - s2["_thread_weight"]

        # new total delta for w1+w2
        new_total = 0.0
        for (w, f), vals in affected.items():
            for v in vals:
                new_total += field_contrib(w, f, v) - old[(w, f, v)]
        tl_after = tl_contrib(w1) + tl_contrib(w2) + tw_contrib(w1) + tw_contrib(w2)
        delta = new_total + (tl_after - tl_before)
        if delta < -1e-12:
            # accept: update stored penalties approximately by recomputing full
            penalties[w1] = wave_penalty(w1)
            penalties[w2] = wave_penalty(w2)
            accepted += 1
        else:
            # revert
            bins[w1][i], bins[w2][j] = s1, s2
            for f in FIELDS:
                v1, v2 = str(s1[f]), str(s2[f])
                if v1 == v2:
                    continue
                counts[w1][f][v2] -= 1
                counts[w1][f][v1] += 1
                counts[w2][f][v1] -= 1
                counts[w2][f][v2] += 1
            tl_cnt[w1] -= (1 if s2["_thread_leak"] else 0) - (1 if s1["_thread_leak"] else 0)
            tl_cnt[w2] -= (1 if s1["_thread_leak"] else 0) - (1 if s2["_thread_leak"] else 0)
            tw_sum[w1] -= s2["_thread_weight"] - s1["_thread_weight"]
            tw_sum[w2] -= s1["_thread_weight"] - s2["_thread_weight"]

    # Verify constraints
    tl_by_wave = [sum(1 for s in b if s["_thread_leak"]) for b in bins]
    assert sum(tl_by_wave) == tl_total
    assert max(tl_by_wave) <= MAX_THREAD_LEAK_PER_WAVE, tl_by_wave
    assert sorted(tl_by_wave) == [3] * 9 + [4] * 3, tl_by_wave
    all_cls = [s["class"] for b in bins for s in b]
    assert len(all_cls) == 150 and len(set(all_cls)) == 150

    # Deterministic order inside wave and wave summary
    band_order = {"low": 0, "medium": 1, "high": 2}
    waves = []
    summary = []
    for wi, b in enumerate(bins):
        b.sort(key=lambda s: (s["group_index"], band_order[s["load_band"]], s["class"]))
        groups = Counter(s["group"] for s in b)
        doms = Counter(s["domain"] for s in b)
        labels = Counter(s["label_name"] for s in b)
        bands = Counter(s["load_band"] for s in b)
        types = Counter(s["scenario_type"] for s in b)
        variants = Counter(s["variant"] for s in b)
        tls = [s["class"] for s in b if s["_thread_leak"]]
        tw = round(sum(s["_thread_weight"] for s in b), 1)
        w = {
            "wave": wi + 1,
            "name": f"{WAVE_PREFIX}_w{wi + 1:02d}",
            "base_port": BASE_PORT_START + wi * BASE_PORT_STEP,
            "size": len(b),
            "classes": [s["class"] for s in b],
            "fqcns": [s["fqcn"] for s in b],
            "scenario_ids": [s["scenario_id"] for s in b],
            "groups": dict(sorted(groups.items())),
            "domains": dict(sorted(doms.items())),
            "labels": dict(sorted(labels.items())),
            "load_bands": dict(sorted(bands.items())),
            "scenario_types": dict(sorted(types.items())),
            "variants": dict(sorted(variants.items())),
            "thread_leak_classes": tls,
            "thread_leaks": len(tls),
            "thread_weight_est_sum": tw,
        }
        waves.append(w)
        summary.append({
            "wave": wi + 1, "name": w["name"], "size": len(b), "base_port": w["base_port"],
            "groups": w["groups"], "domains": w["domains"], "labels": w["labels"],
            "load_bands": w["load_bands"], "scenario_types": w["scenario_types"],
            "variants_count": len(variants), "thread_leaks": w["thread_leaks"],
            "thread_weight_est_sum": tw,
        })

    doc = {
        "corpus_id": CORPUS_ID,
        "manifest": str(MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "seed": SEED,
        "total": len(scenarios),
        "waves_count": len(waves),
        "max_parallel": 13,
        "capacities": CAPS,
        "base_port_start": BASE_PORT_START,
        "base_port_step": BASE_PORT_STEP,
        "balancing_fields": list(FIELDS),
        "thread_leak_definition": ("ExtThreadsLeak*, ExtThreadsHeapLeak*, ExtCrossDomainLeak* with "
                                   "'threads' in domain (39 scenarios total over 12 waves; 3 waves x4 "
                                   "+ 9 waves x3, minimal possible max because ceil(39/12)=4)"),
        "thread_leak_total": tl_total,
        "thread_leak_counts_by_wave": {w["name"]: w["thread_leaks"] for w in waves},
        "max_thread_leak_per_wave_actual": max(tl_by_wave),
        "thread_weight_est_total": round(tw_total, 1),
        "thread_weight_est_by_wave": {w["name"]: w["thread_weight_est_sum"] for w in waves},
        "local_search": {"iterations": iterations, "accepted": accepted},
        "waves": waves,
        "summary": summary,
    }
    (OUT / "waves.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT / 'waves.json'}: {len(waves)} waves, total={sum(w['size'] for w in waves)}")
    print(f"thread_leak_by_wave={tl_by_wave}")
    print(f"thread_weight_by_wave={[w['thread_weight_est_sum'] for w in waves]}")
    for s in summary:
        print(f"w{s['wave']:02d} n={s['size']:2d} port={s['base_port']} "
              f"dom={s['domains']} lab={s['labels']} band={s['load_bands']} "
              f"tl={s['thread_leaks']} tw={s['thread_weight_est_sum']}")


if __name__ == "__main__":
    main()
