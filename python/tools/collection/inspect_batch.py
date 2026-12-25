# -*- coding: utf-8 -*-
"""Print a compact summary of a batch directory (own corpus only)."""
import json
import os
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BATCH_ROOT = ROOT / "runs" / "v10_batches"


def summarize(batch):
    root = BATCH_ROOT / batch
    rows = []
    for sid in sorted(os.listdir(root)):
        d = root / sid
        if not d.is_dir():
            continue
        bp = d / "bundle.json"
        rp = d / "result.json"
        if not bp.exists():
            print("MISSING bundle", sid)
            continue
        b = json.loads(bp.read_text(encoding="utf-8"))
        r = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
        alloc = [x.get("mibps") for x in b.get("allocRate", []) if isinstance(x.get("mibps"), (int, float))]
        ss = b.get("stateStats", [])
        last = ss[-1] if ss else {}
        gc_names = {}
        for g in b.get("gcCollections", []):
            nm = g.get("name", "?")
            gc_names[nm] = gc_names.get(nm, 0) + 1
        heap_peak = max([h.get("heapUsedMiB", 0) or 0 for h in b.get("heap", [])] or [0])
        meta = b.get("metaspace", [])
        meta_start = meta[0].get("usedMiB", 0) if meta else 0
        meta_end = max([m.get("usedMiB", 0) or 0 for m in meta] or [0])
        meta_cls_end = max([m.get("classUsedMiB", 0) or 0 for m in meta] or [0])
        cont = b.get("container", [])
        ctail = cont[-1] if cont else {}
        g1 = (r.get("channels") or {}).get("G1", {})
        print("== %-18s dur=%s schema=%s" % (sid.split(".")[-1], b.get("recording", {}).get("durationSec"), b.get("schemaVersion")))
        if alloc:
            print("   alloc n=%d mean=%.3f median=%.3f max=%.3f MiB/s F6=%.5f" % (
                len(alloc), statistics.mean(alloc), statistics.median(alloc), max(alloc), statistics.mean(alloc) / 512.0))
        print("   requests=%s errors=%s mechanism=%s" % (last.get("requests_total"), last.get("request_errors"), last.get("mechanisms")))
        print("   gc=%s heap_peak=%.2f meta_start=%.2f meta_end=%.2f meta_cls_end=%.2f" % (
            gc_names, heap_peak, meta_start, meta_end, meta_cls_end))
        print("   container tail: direct=%.2f mapped=%.2f memCur=%.2f rss=%.2f" % (
            ctail.get("directMemoryMiB") or 0, ctail.get("mappedMemoryMiB") or 0,
            ctail.get("memCurMiB") or 0, ctail.get("rssMiB") or 0))
        print("   errors=%s globalStatus=%s g1=%s nGc=%s verdict=%s" % (
            b.get("collectionErrors"), (r.get("dataQuality") or {}).get("globalStatus"),
            g1.get("status"), g1.get("nGc"), ((r.get("verdicts") or {}).get("H_heap") or {}).get("verdict")))
        print("   sample keys: alloc=%s" % (list(alloc)[:3],))


if __name__ == "__main__":
    for b in sys.argv[1:]:
        summarize(b)
