# -*- coding: utf-8 -*-
"""Generator for the independent reverse-F6 corpus a_bullet_reverse_f6_stress_20261222.

Emits:
  java/src/apps/a_bullet_reverse_f6_stress_20261222/Scenarios.java
  java/src/apps/a_bullet_reverse_f6_stress_20261222/<90 entrypoints>.java
  a_bullet_reverse_f6_stress_20261222/manifest.json
  a_bullet_reverse_f6_stress_20261222/design_waves.json
  a_bullet_reverse_f6_stress_20261222/README.md

This script only uses its own design tables (independent development from scratch).
"""
import json
import math
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
PKG_DIR = ROOT / "java" / "src" / "apps" / "a_bullet_reverse_f6_stress_20261222"
ART = ROOT / "a_bullet_reverse_f6_stress_20261222"
PKG = "apps.a_bullet_reverse_f6_stress_20261222"
XMX_MIB = 512.0
IDLE_SEC = 620.0
DURATION_SEC = 1800.0

# --------------------------------------------------------------------------
# Profiles (mirror of lab.appkit.GrowthProfile formulas; t is seconds since
# JVM/app start, and the measurement window starts after 620 s of idle).
# --------------------------------------------------------------------------
PROFILES = {
    "C": ("constant", 0.0, 0.0, 0.0, "GrowthProfile.constant()"),
    "P15_900": ("periodic", 0.15, 0.0, 900.0, "GrowthProfile.periodic(0.15, 900.0)"),
    "P12_1800": ("periodic", 0.12, 0.0, 1800.0, "GrowthProfile.periodic(0.12, 1800.0)"),
    "P18_600": ("periodic", 0.18, 0.0, 600.0, "GrowthProfile.periodic(0.18, 600.0)"),
    "P15_600": ("periodic", 0.15, 0.0, 600.0, "GrowthProfile.periodic(0.15, 600.0)"),
    "RTP118": ("ramp_plateau", 300.0, 1.18, 0.0, "GrowthProfile.rampThenPlateau(300.0, 1.18, 0.0)"),
    "RTP115": ("ramp_plateau", 300.0, 1.15, 0.0, "GrowthProfile.rampThenPlateau(300.0, 1.15, 0.0)"),
    "RTP122": ("ramp_plateau", 300.0, 1.22, 0.0, "GrowthProfile.rampThenPlateau(300.0, 1.22, 0.0)"),
    "SW04_900": ("sawtooth", 0.0004, 0.0, 900.0, "GrowthProfile.sawtooth(0.0004, 900.0)"),
    "SW04_1800": ("sawtooth", 0.0004, 0.0, 1800.0, "GrowthProfile.sawtooth(0.0004, 1800.0)"),
    "SW06_900": ("sawtooth", 0.0006, 0.0, 900.0, "GrowthProfile.sawtooth(0.0006, 900.0)"),
    "SW06_1800": ("sawtooth", 0.0006, 0.0, 1800.0, "GrowthProfile.sawtooth(0.0006, 1800.0)"),
    "B13_900": ("bursty", 45.0, 1.4, 900.0, "GrowthProfile.bursty(45.0, 1.4, 900.0)"),
    "B18_90_900": ("bursty", 90.0, 1.8, 900.0, "GrowthProfile.bursty(90.0, 1.8, 900.0)"),
    "B20_60_600": ("bursty", 60.0, 2.0, 600.0, "GrowthProfile.bursty(60.0, 2.0, 600.0)"),
    "D125_1000": ("delayed", 1000.0, 1.25, 0.0, "GrowthProfile.delayed(1000.0, 1.25)"),
    "D122_1300": ("delayed", 1300.0, 1.22, 0.0, "GrowthProfile.delayed(1300.0, 1.22)"),
}


def profile_at(pname, t):
    kind, a, b, period, _ = PROFILES[pname]
    if kind == "constant":
        return 1.0
    if kind == "periodic":
        return max(0.0, 1.0 + a * math.sin(2.0 * math.pi * t / max(1e-9, period)))
    if kind == "ramp_plateau":
        if t < a:
            return 1.0 + (b - 1.0) * (t / max(1e-9, a))
        return b
    if kind == "bursty":
        phase = t % max(1e-9, period)
        return b if phase < a else 1.0
    if kind == "delayed":
        return 1.0 if t < a else b
    if kind == "sawtooth":
        phase = t % max(1e-9, period)
        return max(0.05, 1.0 + a * phase - a * period / 2.0)
    return 1.0


def mean_factor(pname, t0=IDLE_SEC + 2.0, t1=IDLE_SEC + 2.0 + DURATION_SEC, step=0.25):
    n = int(round((t1 - t0) / step))
    s = 0.0
    for i in range(n):
        t = t0 + (i + 0.5) * step
        s += profile_at(pname, t)
    return s / n


BENIGN_PROFILES = ["C", "P15_900", "C", "P12_1800", "RTP118", "C", "SW04_900",
                   "P18_600", "C", "B13_900", "C", "SW04_1800", "P15_600", "RTP115", "C"]
LEAK_PROFILES = ["C", "P15_900", "B18_90_900", "D125_1000", "SW06_900", "C", "P12_1800",
                 "RTP122", "C", "B20_60_600", "P18_600", "SW06_1800", "D122_1300", "C", "P15_600"]

BENIGN_RPS = [40, 44, 48, 52, 56, 60, 64, 38, 42, 46, 50, 54, 58, 62, 45]
BENIGN_PROD_KIB = [900, 940, 980, 1020, 1060, 1100, 1140, 930, 970, 1010, 1050, 1090, 1130, 1170, 1000]
BENIGN_CONC = [4, 5, 6, 4, 5, 6, 8, 4, 5, 6, 4, 5, 6, 8, 5]
LEAK_RPS = [84, 92, 100, 108, 116, 124, 132, 88, 96, 104, 112, 120, 128, 136, 140]
LEAK_PROD_KIB = [2600, 2680, 2760, 2840, 2920, 3000, 3080, 2640, 2720, 2800, 2880, 2960, 3040, 3120, 3160]
LEAK_CONC = [4, 6, 4, 6, 4, 6, 8, 4, 6, 4, 6, 4, 6, 8, 6]

# --------------------------------------------------------------------------
# Variant tables (15 per group)
# --------------------------------------------------------------------------
HEAP_BENIGN = [
    ("heap_ring_overwrite", 64, "fixed-size ring of 64 byte[] slots overwritten per request; evicted payload becomes garbage (bounded)"),
    ("heap_lru_cache", 128, "bounded access-order LinkedHashMap LRU cache (capacity 128 entries) evicting eldest entries"),
    ("heap_deque_bounded", 96, "bounded ArrayDeque (capacity 96) removing the oldest payload before adding the next"),
    ("heap_softref_ring", 128, "ring of 128 SoftReference payload slots (bounded refs, soft refs may clear under pressure; no strong retention)"),
    ("heap_clear_threshold", 256, "HashMap cleared whenever it reaches 256 entries"),
    ("heap_fixed_pool_reuse", 8, "preallocated fixed pool of 8 payload buffers reused in rotation; per-request load is transient churn only"),
    ("heap_rec_ring", 96, "ring of 96 small wrapper records, each holding one payload, overwritten per request"),
    ("heap_priority_queue_evict", 64, "bounded PriorityQueue (capacity 64) polling the head before insert"),
    ("heap_hashset_clear", 128, "HashSet of identity payloads cleared at 128 entries"),
    ("heap_double_buffer_swap", 2, "two payload slots swapped on alternating requests"),
    ("heap_long_array_ring", 64, "ring of 64 long[] arrays (churnBytes/8 elements) overwritten per request"),
    ("heap_fixed_arena", 1, "single preallocated 1 MiB arena touched cyclically; per-request load is transient churn only"),
    ("heap_ttl_cache", 96, "bounded LinkedHashMap (capacity 96) with 60 s TTL eviction checked on the scheduler tick"),
    ("heap_two_tier_evict", 48, "two alternating ArrayList tiers of 48 payloads; a full tier is cleared before reuse"),
    ("heap_ring_periodic_reset", 64, "ring of 64 payload slots with half of the ring dropped every 30 s on the scheduler tick"),
]

META_BENIGN = [
    ("meta_ring32", dict(cap=32, everyN=120, classPayloadBytes=700), "ring of 32 generated classes, one new class per 120 requests, oldest evicted (fresh defining loader per class)"),
    ("meta_ring64", dict(cap=64, everyN=160, classPayloadBytes=700), "ring of 64 generated classes, one new class per 160 requests, oldest evicted"),
    ("meta_fixed128", dict(cap=128, classPayloadBytes=600), "fixed set of 128 generated classes defined once and held (metaspace plateau)"),
    ("meta_fixed256", dict(cap=256, classPayloadBytes=500), "fixed set of 256 small generated classes defined once and held (metaspace plateau)"),
    ("meta_lru48", dict(cap=48, everyN=160, classPayloadBytes=700), "bounded access-order LRU map of 48 generated classes, one new class per 160 requests"),
    ("meta_deque48", dict(cap=48, everyN=160, classPayloadBytes=700), "bounded ArrayDeque of 48 generated classes, oldest evicted before insert"),
    ("meta_clear64", dict(cap=64, everyN=160, classPayloadBytes=650), "ArrayList of generated classes cleared at 64 entries, one new class per 160 requests"),
    ("meta_round_robin_loaders", dict(cap=8, classesPerLoader=4, rotateEveryN=600, classPayloadBytes=600), "8 loader slots x 4 generated classes rotated round-robin; old loader slot replaced every 600 requests"),
    ("meta_two_pool_swap", dict(cap=24, everyN=160, classPayloadBytes=700), "two alternating pools of 24 generated classes; a full pool is cleared before reuse"),
    ("meta_step_refresh40", dict(batch=40, refreshSec=120, classPayloadBytes=700), "batch of 40 generated classes refreshed every 120 s on the scheduler tick (old batch dropped)"),
    ("meta_core16_plus_lru32", dict(coreCount=16, cap=32, everyN=180, classPayloadBytes=650), "fixed core of 16 classes plus bounded LRU of 32 rotating classes"),
    ("meta_softref_ring96", dict(cap=96, everyN=180, classPayloadBytes=650), "ring of 96 SoftReference slots to generated classes, one new class per 180 requests (bounded refs)"),
    ("meta_evict_half64", dict(cap=64, everyN=160, classPayloadBytes=650), "list of at most 64 generated classes evicting the oldest half at capacity"),
    ("meta_fixed40_large", dict(cap=40, classPayloadBytes=3000), "fixed set of 40 larger generated classes (3 KiB Code payload) defined once and held (metaspace plateau)"),
    ("meta_ring24_tick6s", dict(cap=24, definePeriodSec=6.0, classPayloadBytes=700), "ring of 24 generated classes, one new class every 6 s on the scheduler tick (oldest evicted)"),
]

NATIVE_BENIGN = [
    ("native_direct_ring8x128k", dict(cap=8, slotBytes=131072, bufferKind="direct"), "fixed ring of 8 direct 128 KiB buffers (1 MiB total) reused and touched"),
    ("native_direct_ring16x64k", dict(cap=16, slotBytes=65536, bufferKind="direct"), "fixed ring of 16 direct 64 KiB buffers (1 MiB total) reused and touched"),
    ("native_direct_ring12x256k", dict(cap=12, slotBytes=262144, bufferKind="direct"), "fixed ring of 12 direct 256 KiB buffers (3 MiB total) reused and touched"),
    ("native_mapped_ring4x512k", dict(cap=4, slotBytes=524288, bufferKind="mapped"), "fixed ring of 4 mapped 512 KiB file slices (2 MiB total) reused and touched"),
    ("native_direct_ring10x128k", dict(cap=10, slotBytes=131072, bufferKind="direct"), "fixed ring of 10 direct 128 KiB buffers (1.25 MiB total) reused and touched"),
    ("native_direct_ring32x32k", dict(cap=32, slotBytes=32768, bufferKind="direct"), "fixed ring of 32 direct 32 KiB buffers (1 MiB total) reused and touched"),
    ("native_direct_swap2x1m", dict(cap=2, slotBytes=1048576, bufferKind="direct"), "two direct 1 MiB buffers (2 MiB total) swapped and touched on the scheduler tick"),
    ("native_direct_tree12x256k", dict(cap=12, slotBytes=262144, bufferKind="direct"), "fixed TreeMap of 12 direct 256 KiB buffers (3 MiB total) reused and touched"),
    ("native_direct_single2m", dict(cap=1, slotBytes=2097152, bufferKind="direct"), "single direct 2 MiB buffer reused and touched"),
    ("native_mapped_ring4x256k", dict(cap=4, slotBytes=262144, bufferKind="mapped"), "fixed ring of 4 mapped 256 KiB file slices (1 MiB total) reused and touched"),
    ("native_direct_zero6x256k", dict(cap=6, slotBytes=262144, bufferKind="direct"), "fixed pool of 6 direct 256 KiB buffers (1.5 MiB) zeroed/touched every 30 s"),
    ("native_hybrid_ring", dict(cap=6, slotBytes=524288, bufferKind="hybrid", directCap=3, mappedCap=3), "hybrid fixed ring of 3 direct 512 KiB + 3 mapped 256 KiB buffers (2.25 MiB total) reused"),
    ("native_softref_direct8x128k", dict(cap=8, slotBytes=131072, bufferKind="direct_soft"), "bounded array of 8 SoftReference slots to 128 KiB direct buffers (<=1 MiB live), recreated only if cleared"),
    ("native_direct_touch8x128k", dict(cap=8, slotBytes=131072, bufferKind="direct"), "fixed pool of 8 direct 128 KiB buffers (1 MiB) fully touched every 2 s"),
    ("native_mapped_single2m", dict(cap=1, slotBytes=2097152, bufferKind="mapped"), "single mapped 2 MiB file slice reused and touched"),
]

HEAP_LEAK = [
    ("heap_leak_arraylist64k", 24, 65536, "request", "ArrayList<byte[]> of 64 KiB chunks with strong references and no eviction"),
    ("heap_leak_linkedlist64k", 25, 65536, "request", "LinkedList<byte[]> of 64 KiB chunks with strong references and no eviction"),
    ("heap_leak_hashmap32k", 26, 32768, "request", "HashMap<Integer,byte[]> of 32 KiB values with unique keys and no eviction"),
    ("heap_leak_concurrent_map32k", 28, 32768, "request", "ConcurrentHashMap<Integer,byte[]> of 32 KiB values with no eviction"),
    ("heap_leak_long_arrays16k", 30, 16384, "request", "ArrayList<long[]> of 16 KiB primitive arrays retained strongly"),
    ("heap_leak_linked_nodes4k", 32, 4096, "step", "ArrayList of linked heap nodes (prev/next links + 4 KiB payload) grown by time schedule"),
    ("heap_leak_arraydeque48k", 34, 49152, "request", "ArrayDeque<byte[]> of 48 KiB chunks retained strongly"),
    ("heap_leak_treemap32k", 36, 32768, "request", "TreeMap<Integer,byte[]> of 32 KiB values retained strongly"),
    ("heap_leak_slabs128k", 38, 131072, "step", "ArrayList<byte[]> of 128 KiB slabs allocated by time schedule"),
    ("heap_leak_priority_queue4k", 40, 4096, "request", "PriorityQueue<HeapObj> of 4 KiB payload objects, never polled"),
    ("heap_leak_hashset_payload4k", 42, 4096, "request", "HashSet<HeapObj> of distinct 4 KiB payload objects retained strongly"),
    ("heap_leak_strings16k", 44, 16384, "step", "ArrayList<String> of 16 KiB UTF-16 strings (char[8192]) allocated by time schedule"),
    ("heap_leak_graph_nodes2k", 46, 2048, "request", "ArrayList of doubly-linked graph nodes with 2 KiB payloads"),
    ("heap_leak_arena256k", 47, 262144, "request", "ArrayList<byte[]> of 256 KiB arena slabs retained strongly"),
    ("heap_leak_tagged_payload4k", 48, 4096, "step", "ArrayList<HeapObj> of tagged 4 KiB payloads allocated by time schedule"),
]

META_LEAK = [
    ("meta_leak_arraylist_linear", "arraylist", "linear", 2000, 10.0, 0.0, "linear class loading into ArrayList<Class<?>> (strong refs)"),
    ("meta_leak_linkedlist_linear", "linkedlist", "linear", 2600, 11.5, 0.0, "linear class loading into LinkedList<Class<?>> (strong refs)"),
    ("meta_leak_hashmap_linear", "hashmap", "linear", 3200, 13.0, 0.0, "linear class loading into HashMap<Integer,Class<?>> (strong refs)"),
    ("meta_leak_delayed_onset", "arraylist", "delayed", 3800, 15.0, 240.0, "delayed-onset (240 s) linear class loading into ArrayList<Class<?>>"),
    ("meta_leak_burst4_arraylist", "arraylist", "bursts4", 4400, 17.0, 0.0, "four class-loading bursts (25% each) into ArrayList<Class<?>>"),
    ("meta_leak_steps5_hashmap", "hashmap", "steps5", 5000, 19.0, 0.0, "five class-loading steps (20% each) into HashMap<Integer,Class<?>>"),
    ("meta_leak_front_loaded", "arraylist", "front", 5600, 21.0, 0.0, "front-loaded class loading (p=1-(1-u)^2) into ArrayList<Class<?>>"),
    ("meta_leak_back_loaded", "arraylist", "back", 6200, 23.0, 0.0, "back-loaded class loading (p=u^2) into ArrayList<Class<?>>"),
    ("meta_leak_sine_paced", "hashmap", "sine", 6800, 25.0, 0.0, "sine-paced monotone class loading into HashMap<Integer,Class<?>>"),
    ("meta_leak_per_class_loader", "per_class_loader", "linear", 7400, 27.0, 0.0, "one dedicated DefiningLoader per generated class, all retained"),
    ("meta_leak_loader_batches", "loader_batches", "linear", 8000, 28.5, 0.0, "new DefiningLoader every 400 classes, 20 loaders retained with all classes"),
    ("meta_leak_chunked_arrays_delayed", "chunked_arrays", "delayed", 8600, 30.0, 120.0, "delayed-onset (120 s) class loading stored in Class<?>[256] chunks"),
    ("meta_leak_sawtooth_net", "arraylist", "sawtooth_net", 9200, 31.5, 0.0, "alternating fast/slow loading rate (1.6x/0.4x per 300 s), monotone net growth"),
    ("meta_leak_linkedlist_delayed", "linkedlist", "delayed", 5000, 16.0, 180.0, "delayed-onset (180 s) class loading into LinkedList<Class<?>>"),
    ("meta_leak_heavy_arraylist", "arraylist", "sine", 9500, 34.0, 0.0, "9500 generated classes, slightly sine-paced monotone loading into ArrayList<Class<?>>"),
]

NATIVE_LEAK = [
    ("native_leak_direct_arraylist1m", "request", "linear", 24.0, 0.0, 1048576, 0.0, "arraylist", "direct 1 MiB buffers in ArrayList, full-page touch"),
    ("native_leak_direct_linkedlist256k", "request", "linear", 27.0, 0.0, 262144, 0.0, "linkedlist", "direct 256 KiB buffers in LinkedList, full-page touch"),
    ("native_leak_direct_delayed_slabs4m", "step", "delayed", 30.0, 0.0, 4194304, 180.0, "arraylist", "direct 4 MiB slabs, delayed onset 180 s, ArrayList"),
    ("native_leak_mapped_arraylist1m", "step", "linear", 0.0, 33.0, 1048576, 0.0, "arraylist", "mapped 1 MiB file slices in ArrayList, full-page touch"),
    ("native_leak_mapped_arraylist2m", "step", "linear", 0.0, 36.0, 2097152, 0.0, "arraylist", "mapped 2 MiB file slices in ArrayList, full-page touch"),
    ("native_leak_hybrid_linkedhashmap", "request", "linear", 20.0, 19.0, 524288, 0.0, "linkedhashmap", "alternating direct 512 KiB and mapped 512 KiB chunks in LinkedHashMap"),
    ("native_leak_direct_deque8m_slabs", "step", "linear", 42.0, 0.0, 8388608, 0.0, "arraydeque", "direct 8 MiB slabs (last 2 MiB) in ArrayDeque, full-page touch"),
    ("native_leak_direct_treemap256k", "request", "linear", 45.0, 0.0, 262144, 0.0, "treemap", "direct 256 KiB buffers in TreeMap, full-page touch"),
    ("native_leak_direct_hashmap512k", "request", "linear", 48.0, 0.0, 524288, 0.0, "hashmap", "direct 512 KiB buffers in HashMap, full-page touch"),
    ("native_leak_mapped_delayed1572k", "step", "delayed", 0.0, 51.0, 1572864, 90.0, "arraylist", "mapped 1.5 MiB slices, delayed onset 90 s, ArrayList"),
    ("native_leak_direct_frontloaded128k", "step", "front", 54.0, 0.0, 131072, 0.0, "arraylist", "front-loaded (p=1-(1-u)^2) direct 128 KiB buffers in ArrayList"),
    ("native_leak_hybrid_sine_bursty", "step", "sine", 24.0, 31.0, 524288, 0.0, "arraylist", "sine-paced alternating direct 512 KiB + mapped 512 KiB buffers"),
    ("native_leak_mapped_chunked_arrays_delayed", "step", "delayed", 0.0, 57.0, 2097152, 240.0, "chunked_arrays", "delayed-onset (240 s) mapped 2 MiB slices in ByteBuffer[64] chunks"),
    ("native_leak_hybrid_sine_direct1m", "step", "sine", 32.0, 32.0, 1048576, 0.0, "arraylist", "sine-paced alternating direct 1 MiB + mapped 1 MiB buffers"),
    ("native_leak_heavy_hybrid2m_chunks", "request", "linear", 32.0, 48.0, 2097152, 0.0, "arraylist", "heaviest: direct 2 MiB x16 + mapped 2 MiB x24 chunks in ArrayList, full-page touch"),
]

GROUPS = [
    # (entry prefix, domain, label, profile list, rps list, prod list, conc list)
    ("HeapBenign", "heap", "benign", BENIGN_PROFILES, BENIGN_RPS, BENIGN_PROD_KIB, BENIGN_CONC),
    ("HeapLeak", "heap", "leak", LEAK_PROFILES, LEAK_RPS, LEAK_PROD_KIB, LEAK_CONC),
    ("MetaBenign", "metaspace", "benign", BENIGN_PROFILES, BENIGN_RPS, BENIGN_PROD_KIB, BENIGN_CONC),
    ("MetaLeak", "metaspace", "leak", LEAK_PROFILES, LEAK_RPS, LEAK_PROD_KIB, LEAK_CONC),
    ("NativeBenign", "native", "benign", BENIGN_PROFILES, BENIGN_RPS, BENIGN_PROD_KIB, BENIGN_CONC),
    ("NativeLeak", "native", "leak", LEAK_PROFILES, LEAK_RPS, LEAK_PROD_KIB, LEAK_CONC),
]

DOMAIN_TAG = {"heap": "HEAP", "metaspace": "METASPACE", "native": "NATIVE"}


def esc_java(s):
    return (str(s).replace("\\", "\\\\").replace('"', '\\"')
            .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))


def fmt_num(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v == int(v):
            return "%.1f" % v
        return repr(v)
    return None


def main():
    PKG_DIR.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    # Precompute mean factors
    mean_factors = {name: mean_factor(name) for name in PROFILES}
    print("profile mean factors:")
    for k in sorted(mean_factors):
        print("  %-12s %.6f" % (k, mean_factors[k]))

    scenarios = []
    seed_base = 202612220000

    for gi, (prefix, domain, label, prof_list, rps_list, prod_list, conc_list) in enumerate(GROUPS):
        for vi in range(1, 16):
            v = vi - 1
            pname = prof_list[(v + 5 * (gi // 2)) % 15]
            mf = mean_factors[pname]
            rps = float(rps_list[v])
            prod_kib = float(prod_list[v])
            conc = float(conc_list[v])
            # per-request churn bytes so that mean alloc = rps*churn*mf
            raw_bytes = prod_kib * 1024.0 / (rps * mf)
            churn_bytes = max(256, int(round(raw_bytes / 8.0)) * 8)
            expected_alloc = rps * (churn_bytes / 1048576.0) * mf
            tag2 = "%s%02d" % (prefix[:2].upper(), vi)  # HE->HE, ME->ME, NA->NA ... use explicit below
            if prefix == "HeapBenign":
                tag2 = "HB%02d" % vi
            elif prefix == "HeapLeak":
                tag2 = "HL%02d" % vi
            elif prefix == "MetaBenign":
                tag2 = "MB%02d" % vi
            elif prefix == "MetaLeak":
                tag2 = "ML%02d" % vi
            elif prefix == "NativeBenign":
                tag2 = "NB%02d" % vi
            elif prefix == "NativeLeak":
                tag2 = "NL%02d" % vi

            cls = "%s%02d" % (prefix, vi)
            fqcn = PKG + "." + cls
            sid = "ABSTH_REV_%s_%s_%02d" % (DOMAIN_TAG[domain], label.upper(), vi)
            seed = seed_base + gi * 100 + vi
            prof_expr = PROFILES[pname][4]
            params = {}
            kind = None
            mech_factory = None

            if prefix == "HeapBenign":
                key, cap, desc = HEAP_BENIGN[v]
                scenario_class = key
                params.update({"variant": key, "churnBytes": churn_bytes, "cap": cap})
                if vi == 12:
                    params["arenaBytes"] = 1048576
                    alloc_mode = "fixed_arena_plus_transient_churn"
                elif vi == 6:
                    alloc_mode = "fixed_pool_plus_transient_churn"
                elif vi == 11:
                    alloc_mode = "long_array_ring"
                else:
                    alloc_mode = "bounded_payload_cache"
                params["allocationMode"] = alloc_mode
                retention = "%s; per-request allocation %d B in bounded structure (cap=%d)" % (desc, churn_bytes, cap)
                classification = ("Benign: all retained payloads live in a strictly bounded structure with eviction/clear/ring "
                                  "replacement; occupancy plateaus and no net retention accumulates. Reverse-F6 design lowers load/allocRate "
                                  "relative to leak scenarios.")
                growth = ("bounded plateau: live payload bounded by cap=%d x ~%.1f KiB; no net heap growth; "
                          "profile=%s (mean load factor %.3f)" % (cap, churn_bytes / 1024.0, pname, mf))
                expected_detect = ("heap channel: flat/plateau after warmup (no monotone growth); low allocRate band "
                                   "(expected ~%.2f MiB/s, F6~%.4f)" % (expected_alloc, expected_alloc / XMX_MIB))
                leak_types = ""
                combination = ("reverse_f6_stress|domain=heap|label=benign|variant=%s|profile=%s|load_band=benign_low|retention=bounded" % (key, pname))
                mech_factory = "() -> new HeapBenignMech(%d)" % vi
                desc_full = ("Reverse-F6 heap BENIGN variant %02d (%s): %s. Low-load profile %s, base %.0f rps x %.0f conc, "
                             "per-request alloc %d B -> expected mean allocRate ~%.2f MiB/s (F6~%.4f)." %
                             (vi, key, desc, pname, rps, conc, churn_bytes, expected_alloc, expected_alloc / XMX_MIB))
            elif prefix == "HeapLeak":
                key, retain_mib, chunk_bytes, driver, desc = HEAP_LEAK[v]
                scenario_class = key
                step_driven = 1 if driver == "step" else 0
                params.update({
                    "variant": key, "churnBytes": churn_bytes, "retainMiB": float(retain_mib),
                    "chunkBytes": chunk_bytes, "driver": driver, "stepDriven": step_driven,
                    "baseRps": rps, "profileMeanFactor": round(mf, 6),
                    "retentionSchedule": ("time-linear 1750 s" if step_driven else "per-request accumulator completing by ~1750 s"),
                })
                retention = ("%s; strong references retained until process exit (target +%.0f MiB net over 1800 s)" % (desc, retain_mib))
                classification = ("Leak: strong references into a growing container with no eviction; expected heap net growth +%.0f MiB "
                                  "over 1800 s. Reverse-F6 design raises load/allocRate relative to benign so F6 is high for leak." % retain_mib)
                growth = ("monotone heap growth +%.0f MiB net over 1800 s (driver=%s, chunk=%d B); transient churn %.1f KiB/request; "
                          "profile=%s (mean factor %.3f)" % (retain_mib, driver, chunk_bytes, churn_bytes / 1024.0, pname, mf))
                expected_detect = ("heap channel: sustained monotone growth ~+%.0f MiB over 1800 s with live strong refs; high allocRate band "
                                   "(expected ~%.2f MiB/s, F6~%.4f)" % (retain_mib, expected_alloc + retain_mib / 1800.0,
                                                                          (expected_alloc + retain_mib / 1800.0) / XMX_MIB))
                leak_types = "heap_strong_reference,heap_unbounded_collection"
                combination = ("reverse_f6_stress|domain=heap|label=leak|variant=%s|profile=%s|load_band=leak_high|retention=strong_growth" % (key, pname))
                mech_factory = "() -> new HeapLeakMech(%d)" % vi
                desc_full = ("Reverse-F6 heap LEAK variant %02d (%s): %s. High-load profile %s, base %.0f rps x %.0f conc, "
                             "transient churn %d B + retained +%.0f MiB -> expected mean allocRate ~%.2f MiB/s (F6~%.4f)." %
                             (vi, key, desc, pname, rps, conc, churn_bytes, retain_mib,
                              expected_alloc + retain_mib / 1800.0, (expected_alloc + retain_mib / 1800.0) / XMX_MIB))
            elif prefix == "MetaBenign":
                key, extra, desc = META_BENIGN[v]
                scenario_class = key
                params.update({"variant": key, "churnBytes": churn_bytes})
                for k2, v2 in extra.items():
                    params[k2] = v2
                cap = extra.get("cap", extra.get("batch", 0))
                retention = ("%s; generated classes/loaders are bounded by fixed capacities and evicted/refreshed, "
                             "total generated classes per run <= ~1200" % desc)
                classification = ("Benign: generated classes live in a bounded ring/LRU/pool or fixed plateau set with eviction/refresh; "
                                  "no unbounded class or ClassLoader retention. Reverse-F6 design lowers load/allocRate relative to leak.")
                growth = ("bounded plateau in metaspace: %s; <= ~1200 total class definitions over 1800 s; "
                          "profile=%s (mean factor %.3f)" % (desc, pname, mf))
                expected_detect = ("metaspace channel: bounded occupancy / small plateau with no sustained monotone growth; low allocRate band "
                                   "(expected ~%.2f MiB/s, F6~%.4f)" % (expected_alloc, expected_alloc / XMX_MIB))
                leak_types = ""
                combination = ("reverse_f6_stress|domain=metaspace|label=benign|variant=%s|profile=%s|load_band=benign_low|retention=bounded_classes" % (key, pname))
                mech_factory = '() -> new MetaBenignMech(%d, "%s")' % (vi, tag2)
                desc_full = ("Reverse-F6 metaspace BENIGN variant %02d (%s): %s. Low-load profile %s, base %.0f rps x %.0f conc, "
                             "transient churn %d B -> expected mean allocRate ~%.2f MiB/s (F6~%.4f)." %
                             (vi, key, desc, pname, rps, conc, churn_bytes, expected_alloc, expected_alloc / XMX_MIB))
            elif prefix == "MetaLeak":
                key, storage, schedule, target_classes, target_mib, onset_sec, desc = META_LEAK[v]
                scenario_class = key
                payload_bytes = int(round(target_mib * 1048576.0 / target_classes - 2243.0))
                payload_bytes = max(600, payload_bytes)
                params.update({
                    "variant": key, "churnBytes": churn_bytes, "targetClasses": target_classes,
                    "payloadBytes": payload_bytes, "targetMetaMiB": float(target_mib),
                    "schedule": schedule, "storage": storage, "onsetSec": float(onset_sec),
                    "endSpanSec": 1770.0, "baseRps": rps, "profileMeanFactor": round(mf, 6),
                })
                retention = ("%s; all generated classes strongly retained (target %d classes, ~+%.0f MiB metaspace over 1800 s)" %
                             (desc, target_classes, target_mib))
                classification = ("Leak: classes/ClassLoaders stay strongly reachable; expected metaspace net growth ~+%.0f MiB and "
                                  "+%d classes over 1800 s. Reverse-F6 design raises load/allocRate relative to benign." %
                                  (target_mib, target_classes))
                growth = ("monotone metaspace growth ~+%.0f MiB, +%d loaded classes over 1800 s (schedule=%s, storage=%s, "
                          "payload=%d B/class); profile=%s (mean factor %.3f)" %
                          (target_mib, target_classes, schedule, storage, payload_bytes, pname, mf))
                expected_detect = ("metaspace channel: monotone growth ~+%.0f MiB with +%d classes retained; high allocRate band "
                                   "(expected ~%.2f MiB/s, F6~%.4f)" % (target_mib, target_classes,
                                                                          expected_alloc + target_mib / 1800.0,
                                                                          (expected_alloc + target_mib / 1800.0) / XMX_MIB))
                leak_types = "metaspace_class_retention,metaspace_classloader_retention"
                combination = ("reverse_f6_stress|domain=metaspace|label=leak|variant=%s|profile=%s|load_band=leak_high|retention=class_growth" % (key, pname))
                mech_factory = '() -> new MetaLeakMech(%d, "%s")' % (vi, tag2)
                desc_full = ("Reverse-F6 metaspace LEAK variant %02d (%s): %s. High-load profile %s, base %.0f rps x %.0f conc, "
                             "transient churn %d B + %d classes (~%.0f MiB target) -> expected mean allocRate ~%.2f MiB/s (F6~%.4f)." %
                             (vi, key, desc, pname, rps, conc, churn_bytes, target_classes, target_mib,
                              expected_alloc + target_mib / 1800.0, (expected_alloc + target_mib / 1800.0) / XMX_MIB))
            elif prefix == "NativeBenign":
                key, extra, desc = NATIVE_BENIGN[v]
                scenario_class = key
                params.update({"variant": key, "churnBytes": churn_bytes})
                for k2, v2 in extra.items():
                    params[k2] = v2
                budget_mib = extra["cap"] * extra["slotBytes"] / 1048576.0
                retention = ("%s; fixed off-heap budget ~%.2f MiB, reused (no per-request direct/mapped allocation)" % (desc, budget_mib))
                classification = ("Benign: direct/mapped buffers form a fixed bounded pool reused in place; off-heap footprint plateaus "
                                  "at <= %.2f MiB with no net growth. Reverse-F6 design lowers load/allocRate relative to leak." % budget_mib)
                growth = ("bounded offheap plateau ~%.2f MiB (%s); profile=%s (mean factor %.3f)" % (budget_mib, desc, pname, mf))
                expected_detect = ("native channel: flat/plateau offheap direct+mapped counters; no monotone growth; low allocRate band "
                                   "(expected ~%.2f MiB/s, F6~%.4f)" % (expected_alloc, expected_alloc / XMX_MIB))
                leak_types = ""
                combination = ("reverse_f6_stress|domain=native|label=benign|variant=%s|profile=%s|load_band=benign_low|retention=bounded_buffers" % (key, pname))
                mech_factory = '() -> new NativeBenignMech(%d, "%s")' % (vi, tag2)
                desc_full = ("Reverse-F6 native BENIGN variant %02d (%s): %s. Low-load profile %s, base %.0f rps x %.0f conc, "
                             "transient churn %d B -> expected mean allocRate ~%.2f MiB/s (F6~%.4f)." %
                             (vi, key, desc, pname, rps, conc, churn_bytes, expected_alloc, expected_alloc / XMX_MIB))
            else:  # NativeLeak
                (key, driver, schedule, direct_mib, mapped_mib, chunk_bytes, onset_sec, storage, desc) = NATIVE_LEAK[v]
                scenario_class = key
                total_mib = direct_mib + mapped_mib
                params.update({
                    "variant": key, "churnBytes": churn_bytes, "totalMiB": float(total_mib),
                    "directMiB": float(direct_mib), "mappedMiB": float(mapped_mib),
                    "chunkBytes": chunk_bytes, "driver": driver, "schedule": schedule,
                    "onsetSec": float(onset_sec), "storage": storage,
                    "baseRps": rps, "profileMeanFactor": round(mf, 6),
                    "retentionSchedule": ("time-scheduled to 1750 s" if driver == "step" else "per-request accumulator completing by ~1750 s"),
                })
                retention = ("%s; buffers strongly referenced until process exit (target +%.0f MiB offheap over 1800 s)" % (desc, total_mib))
                classification = ("Leak: strong references keep direct/mapped buffers alive with no release; expected offheap net growth "
                                  "+%.0f MiB (%.0f direct + %.0f mapped) over 1800 s. Reverse-F6 design raises load/allocRate relative to benign." %
                                  (total_mib, direct_mib, mapped_mib))
                growth = ("monotone offheap growth +%.0f MiB (%.0f direct + %.0f mapped, chunk=%d KiB) over 1800 s "
                          "(driver=%s, schedule=%s, storage=%s); profile=%s (mean factor %.3f)" %
                          (total_mib, direct_mib, mapped_mib, chunk_bytes // 1024, driver, schedule, storage, pname, mf))
                expected_detect = ("native channel: monotone direct/mapped buffer growth ~+%.0f MiB with touched pages; high allocRate band "
                                   "(expected ~%.2f MiB/s, F6~%.4f)" % (total_mib, expected_alloc + total_mib / 1800.0,
                                                                          (expected_alloc + total_mib / 1800.0) / XMX_MIB))
                leak_types = "native_offheap_retention,native_buffer_retention"
                combination = ("reverse_f6_stress|domain=native|label=leak|variant=%s|profile=%s|load_band=leak_high|retention=buffer_growth" % (key, pname))
                mech_factory = '() -> new NativeLeakMech(%d, "%s")' % (vi, tag2)
                desc_full = ("Reverse-F6 native LEAK variant %02d (%s): %s. High-load profile %s, base %.0f rps x %.0f conc, "
                             "transient churn %d B + +%.0f MiB offheap -> expected mean allocRate ~%.2f MiB/s (F6~%.4f)." %
                             (vi, key, desc, pname, rps, conc, churn_bytes, total_mib,
                              expected_alloc + total_mib / 1800.0, (expected_alloc + total_mib / 1800.0) / XMX_MIB))

            expected_mean_alloc = expected_alloc + ((params.get("retainMiB", 0.0) / 1800.0) if label == "leak" else 0.0)
            if label == "leak" and domain == "metaspace":
                expected_mean_alloc = expected_alloc + params["targetMetaMiB"] / 1800.0
            if label == "leak" and domain == "native":
                expected_mean_alloc = expected_alloc + params["totalMiB"] / 1800.0

            sc = {
                "index": len(scenarios) + 1,
                "group": prefix,
                "class": cls,
                "fqcn": fqcn,
                "scenario_id": sid,
                "domain": domain,
                "label": label,
                "scenario_type": label,
                "scenario_class": scenario_class,
                "variant": vi,
                "variant_key": scenario_class,
                "mechanism": mech_factory,
                "seed": seed,
                "profile": pname,
                "profile_expr": prof_expr,
                "profile_mean_factor": round(mf, 6),
                "base_rps": rps,
                "base_conc": conc,
                "params": params,
                "description": desc_full,
                "expected": ("Sustained " + ("leak growth" if label == "leak" else "bounded plateau") +
                             " in domain " + domain + "; measured allocRate mean in " +
                             ("high leak band" if label == "leak" else "low benign band") +
                             " (design target ~%.2f MiB/s, F6 ~%.4f)." % (expected_mean_alloc, expected_mean_alloc / XMX_MIB)),
                "expectedBehavior": ("Sustained " + ("leak growth" if label == "leak" else "bounded plateau") +
                                     " in domain " + domain + "; measured allocRate mean in " +
                                     ("high leak band" if label == "leak" else "low benign band") +
                                     " (design target ~%.2f MiB/s, F6 ~%.4f)." % (expected_mean_alloc, expected_mean_alloc / XMX_MIB)),
                "expectedGrowthPattern": growth,
                "expectedMemoryDomain": domain,
                "expectedDetection": expected_detect,
                "retentionMechanism": retention,
                "classificationRationale": classification,
                "leakTypes": leak_types,
                "combination": combination,
                "design": {
                    "expected_mean_alloc_mibps": round(expected_mean_alloc, 4),
                    "expected_f6": round(expected_mean_alloc / XMX_MIB, 6),
                    "churn_bytes": churn_bytes,
                    "mean_profile_factor": round(mf, 6),
                },
            }
            scenarios.append(sc)

    assert len(scenarios) == 90
    # ---------------------------------------------------------------- Java
    lines = []
    lines.append("package %s;" % PKG)
    lines.append("")
    lines.append("import lab.appkit.AppDefinition;")
    lines.append("import lab.appkit.GrowthProfile;")
    lines.append("")
    lines.append("/** Generated scenario definitions for the independent reverse-F6 stress corpus. */")
    lines.append("final class Scenarios {")
    lines.append("")
    lines.append("    private Scenarios() {")
    lines.append("    }")
    lines.append("")

    groups_order = [
        ("HeapBenign", "heapBenign", 0),
        ("HeapLeak", "heapLeak", 1),
        ("MetaBenign", "metaBenign", 2),
        ("MetaLeak", "metaLeak", 3),
        ("NativeBenign", "nativeBenign", 4),
        ("NativeLeak", "nativeLeak", 5),
    ]
    for prefix, mname, gi in groups_order:
        lines.append("    static AppDefinition %s(int v) {" % mname)
        lines.append("        switch (v) {")
        for vi in range(1, 16):
            cls = "%s%02d" % (prefix, vi)
            lines.append("            case %d: return %s();" % (vi, cls[0].lower() + cls[1:]))
        lines.append('            default: throw new IllegalArgumentException("variant " + v);')
        lines.append("        }")
        lines.append("    }")
        lines.append("")

    for sc in scenarios:
        cls = sc["class"]
        method = cls[0].lower() + cls[1:]
        lines.append("    private static AppDefinition %s() {" % method)
        lines.append('        return AppDefinition.of("%s", "%s", "%s")' % (
            esc_java(sc["scenario_id"]), esc_java(sc["scenario_type"]), esc_java(sc["scenario_class"])))
        for field, jname in [
            ("description", "description"),
            ("expectedBehavior", "expected"),
            ("expectedGrowthPattern", "expectedGrowthPattern"),
            ("expectedMemoryDomain", "expectedMemoryDomain"),
            ("expectedDetection", "expectedDetection"),
            ("retentionMechanism", "retentionMechanism"),
            ("classificationRationale", "classificationRationale"),
            ("leakTypes", "leakTypes"),
            ("combination", "combination"),
        ]:
            lines.append('            .%s("%s")' % (jname, esc_java(sc[field])))
        for k, val in sc["params"].items():
            num = fmt_num(val)
            if num is not None:
                lines.append('            .param("%s", %s)' % (esc_java(k), num))
            else:
                lines.append('            .param("%s", "%s")' % (esc_java(k), esc_java(val)))
        lines.append("            .profile(%s)" % sc["profile_expr"])
        lines.append("            .load(%s, %s)" % (fmt_num(float(sc["base_rps"])), fmt_num(float(sc["base_conc"]))))
        lines.append("            .seed(%dL)" % sc["seed"])
        lines.append("            .tickMs(200L)")
        lines.append("            .mechanism(%s)" % sc["mechanism"])
        lines.append("            .build();")
        lines.append("    }")
        lines.append("")
    lines.append("}")
    (PKG_DIR / "Scenarios.java").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Entrypoints
    for sc in scenarios:
        cls = sc["class"]
        body = (
            "package %s;\n\n"
            "import lab.appkit.App;\n"
            "import lab.appkit.AppDefinition;\n\n"
            "/** Entrypoint for %s (reverse-F6 stress corpus). */\n"
            "public final class %s {\n\n"
            "    public static void main(String[] args) {\n"
            "        App.run(define());\n"
            "    }\n\n"
            "    public static AppDefinition define() {\n"
            "        return Scenarios.%s(%d);\n"
            "    }\n"
            "}\n" % (PKG, esc_java(sc["scenario_id"]), cls, sc["group"][0].lower() + sc["group"][1:], sc["variant"])
        )
        (PKG_DIR / (cls + ".java")).write_text(body, encoding="utf-8")

    # ---------------------------------------------------------------- manifest
    manifest = {
        "corpus": "a_bullet_reverse_f6_stress_20261222",
        "purpose": "Independent reverse-F6 stress-test corpus: load/allocation (F6) is deliberately INVERTED relative to the usual corpus - leak scenarios carry substantially higher transient allocation/load than benign scenarios in every memory domain (heap, metaspace, native).",
        "warning": "CONTROL / STRESS-TEST CORPUS. Not for detector/ML training or evaluation without explicit permission. Leak scenarios are intentionally high-load and benign scenarios deliberately low-load; any classifier trained on this corpus would learn the reversed F6 shortcut rather than memory-retention semantics.",
        "package": PKG,
        "java_src_dir": str(PKG_DIR),
        "generator": str(ART / "build_corpus.py"),
        "scenario_count": 90,
        "counts": {
            "benign": 45,
            "leak": 45,
            "domains": {"heap": 30, "metaspace": 30, "native": 30},
            "groups": {g[0]: 15 for g in GROUPS},
        },
        "harness": {"duration_sec": 1800, "idle_sec": 620, "heap": "512m", "java": "24"},
        "f6_definition": "mean(allocRateMiBps)/512 (Xmx 512 MiB)",
        "load_design": {
            "benign_mean_alloc_mibps_target": [
                min(s["design"]["expected_mean_alloc_mibps"] for s in scenarios if s["label"] == "benign"),
                max(s["design"]["expected_mean_alloc_mibps"] for s in scenarios if s["label"] == "benign"),
            ],
            "leak_mean_alloc_mibps_target": [
                min(s["design"]["expected_mean_alloc_mibps"] for s in scenarios if s["label"] == "leak"),
                max(s["design"]["expected_mean_alloc_mibps"] for s in scenarios if s["label"] == "leak"),
            ],
            "note": "per-request transient churn calibrated with profile mean factor over window [622, 2422] s; leak band reduced after pilot v1 heap-peak projection (was 2.85-3.93 MiB/s; heap retention capped 48 MiB)",
        },
        "scenarios": scenarios,
    }
    (ART / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------------------------------------------------------- waves
    interleaved = []
    by_group = {}
    for sc in scenarios:
        by_group.setdefault(sc["group"], {})[sc["variant"]] = sc
    for vi in range(1, 16):
        for prefix, _, _ in groups_order:
            interleaved.append(by_group[prefix][vi])
    sizes = [13, 13, 13, 13, 13, 13, 12]
    waves = []
    pos = 0
    for wi, size in enumerate(sizes, start=1):
        chunk = interleaved[pos:pos + size]
        pos += size
        waves.append({
            "wave": wi,
            "name": "col_absth_rev_20261222_w%02d" % wi,
            "base_port": 33000 + (wi - 1) * 20,
            "size": size,
            "scenarios": [s["fqcn"] for s in chunk],
            "scenario_ids": [s["scenario_id"] for s in chunk],
        })
    assert pos == 90
    pilot = [
        PKG + ".HeapBenign01", PKG + ".MetaBenign01", PKG + ".NativeBenign01",
        PKG + ".HeapLeak13", PKG + ".HeapLeak15", PKG + ".HeapLeak04",
        PKG + ".MetaLeak15", PKG + ".NativeLeak15",
    ]
    pilot_v1 = [
        PKG + ".HeapBenign01", PKG + ".MetaBenign01", PKG + ".NativeBenign01",
        PKG + ".HeapLeak13", PKG + ".HeapLeak04", PKG + ".MetaLeak15",
        PKG + ".NativeLeak15", PKG + ".NativeLeak06",
    ]
    design = {
        "waves": waves,
        "pilot": {
            "name": "col_absth_rev_pilot2_20261222",
            "base_port": 33000,
            "duration_sec": 300,
            "idle_sec": 620,
            "heap": "512m",
            "scenarios": pilot,
            "scenario_ids": [next(s["scenario_id"] for s in scenarios if s["fqcn"] == f) for f in pilot],
            "note": "pilot v2 after heap-peak projection mitigations (leak band 2.54-3.09 MiB/s; heap retention max 48 MiB; meta payload recalibrated; native heavy chunks 2 MiB)",
        },
        "pilot_v1_archived": {
            "name": "col_absth_rev_pilot_20261222",
            "base_port": 33000,
            "duration_sec": 300,
            "idle_sec": 620,
            "heap": "512m",
            "scenarios": pilot_v1,
            "note": "first pilot: showed peak heap ~304 MiB at 300 s for leak, triggered heap-peak projection and mitigations",
        },
    }
    (ART / "design_waves.json").write_text(json.dumps(design, ensure_ascii=False, indent=2), encoding="utf-8")

    # sanity report
    for label in ("benign", "leak"):
        vals = [s["design"]["expected_mean_alloc_mibps"] for s in scenarios if s["label"] == label]
        print("%s expected alloc MiB/s: min=%.3f max=%.3f" % (label, min(vals), max(vals)))
    print("scenarios=%d java entrypoints written to %s" % (len(scenarios), PKG_DIR))


if __name__ == "__main__":
    main()
