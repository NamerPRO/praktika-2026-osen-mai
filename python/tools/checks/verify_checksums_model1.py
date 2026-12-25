#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify CHECKSUMS_SHA256.txt for CANDIDATE_FINAL_MODEL_1.

Usage: python verify_checksums.py [--root .]
The checksum file contains lines: <sha256>  <relative/path>.
Exits 0 if all files match, 2 if any mismatch/missing.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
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
        rel = rel.strip()
        if rel.startswith("*"):
            rel = rel[1:]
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
