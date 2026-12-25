#!/usr/bin/env python3
"""Независимый кросс-чек f24 (§7 Final2.md) по артефактам прогона.

Читает bundle.json (ряд retention) и result.json (G2: кандидаты, f24),
пересчитывает f24 по документированному определению
(docs/SPEC_AMBIGUITIES.md #19):

  сигнатура пути = цепочка классов-держателей с именами полей + GC-корень,
  где  (а) индекс слота массива [i] / [i/size] -> "[]",
       (б) подряд идущие переходы к одному классу схлопываются;

  f24 = сумма по классам top-N_cand (модальная сигнатура класса) / все выборки.

Реализация НЕ зависит от Java-кода: совпадение значений — независимое
доказательство корректности вычисления G2.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict

ARRAY_INDEX = re.compile(r"\[\d+(?:/\d+)?\]")


def normalized_signature(chain: list[str], root: str) -> str:
    out: list[str] = []
    prev_cls: str | None = None
    for e in chain:
        if " -> " in e:
            label, cls = e.rsplit(" -> ", 1)
        else:
            label, cls = "", e
        label = ARRAY_INDEX.sub("[]", label)
        if cls != prev_cls:
            out.append(cls if not label else f"{label} -> {cls}")
            prev_cls = cls
    return " > ".join(out) + " @@ " + root


def f24(samples: list[dict], top: set[str]) -> float | None:
    by_class: dict[str, Counter] = defaultdict(Counter)
    for s in samples:
        cls = s["objectClass"]
        if top and cls not in top:
            continue
        by_class[cls][normalized_signature(s["referrerChain"], s.get("retentionRoot") or "")] += 1
    total = sum(sum(c.values()) for c in by_class.values())
    if total == 0:
        return None
    modal = sum(max(c.values()) for c in by_class.values())
    return modal / total


def main(run_dir: str) -> int:
    bundle = json.load(open(f"{run_dir}/bundle.json", encoding="utf-8"))
    result = json.load(open(f"{run_dir}/result.json", encoding="utf-8"))
    g2 = (result.get("channels") or {}).get("G2") or {}
    retention = bundle.get("retention") or []

    with_chains = [s for s in retention if len(s.get("referrerChain") or []) >= 2]
    with_root = [s for s in with_chains if (s.get("retentionRoot") or "").strip()]
    print(f"retention samples={len(retention)} withChains>=2={len(with_chains)} withRoot={len(with_root)}")

    top = {c["class"] for c in (g2.get("candidates") or [])}
    print(f"top-N candidates (result.json G2): {sorted(top) or '(none — считаем по всем классам)'}")

    mine = f24(with_chains, top)
    theirs = g2.get("f24_retention_repeatability")
    print(f"f24 java   = {theirs}")
    print(f"f24 python = {mine}")
    if mine is None or theirs is None:
        print("VERDICT: MISMATCH (одна из сторон не вычислена)")
        return 1
    ok = abs(mine - theirs) < 1e-9
    print(f"VERDICT: {'MATCH' if ok else 'MISMATCH'} (|diff|={abs(mine - theirs):.3e})")

    if with_chains:
        s = with_chains[0]
        print("\nпример цепочки:")
        print(f"  {s['objectClass']} @@ {s.get('retentionRoot')}")
        for e in s["referrerChain"]:
            print(f"    {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
