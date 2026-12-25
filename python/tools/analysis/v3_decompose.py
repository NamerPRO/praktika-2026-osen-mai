#!/usr/bin/env python3
"""Разложение 2x2 по нормировке и ряду на корпусе v3 (100 окон) — офлайн,
по существующим артефактам, без новых прогонов.

Ветки:
  A. union-ряд + старая clip      = фактически измеренный S_g1 (из result.json);
  B. union-ряд + S_v2=f1.5(e)     — из полей result.json (deltaHatH, deltaHMin, hMaxR);
  C. Full-only+дедуп + старая clip — пересчёт ряда из bundle.gc;
  D. Full-only+дедуп + S_v2      — то же, новая нормировка.

Вердикт-аналог: POTENTIAL <=> max(S_g1, S_g2_измеренный) >= 0.7
(F0, T_trigger=0.7; капы warmup не/bind, k<=1 при G1_UNCALIBRATED).
Окна с n_Full<3: Full-only-ветка недоступна (fallback-канал не реализован)
— фиксируются отдельно, в ветках C/D не участвуют.
Всё с ДИ Вильсона; зерно не нужно (детерминированный пересчёт).
"""
import json
import os
import sys

import numpy as np

ROOT = sys.argv[1] if len(sys.argv) > 1 else 'runs/verify_20261125_203228'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'tools/v3_decompose_raw.json'
CAT = 'catalog/index.json'
NU = 0.02
EPS_H = 0.1
GAMMA = 0.25
A = 1.5
TRIGGER = 0.7


def wilson(k, n):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    z = 1.959964
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def f_v2(e):
    return e / np.sqrt(A * A + e * e)


def clip01(x):
    return min(1.0, max(0.0, x))


def full_only_series(bundle):
    rec = bundle['recording']
    start, end = rec['startSec'], rec['endSec']
    f = sorted([g for g in (bundle.get('gc') or [])
                if 'Full' in str(g.get('name', '')) and g.get('when') == 'After GC'
                and start <= g['t'] <= end], key=lambda g: g['t'])
    T, Y = [], []
    for g in f:
        if T and g['t'] - T[-1] <= 1.0:
            T[-1], Y[-1] = g['t'], g['heapUsedMiB']
        else:
            T.append(g['t'])
            Y.append(g['heapUsedMiB'])
    return np.array(T), np.array(Y)


def ts_slope(t, y):
    n = len(t)
    i, j = np.triu_indices(n, 1)
    return float(np.median((y[j] - y[i]) / (t[j] - t[i])))


def dH_min(y, hmax):
    """Пол значимости: как в G1 (ранняя треть >=3 точек, иначе ёмкостной fallback)."""
    k = max(1, len(y) // 3)
    if k >= 3:
        medE = float(np.median(y[:k]))
        return NU * max(hmax - medE, EPS_H * hmax), False
    return NU * hmax, True


def s_on_series(t, y, hmax):
    """(старая clip, новая v2, e, n, dHat, dMin) по ряду; None если ряд <3 точек."""
    if len(t) < 3:
        return None
    b = ts_slope(t, y)
    tObs = float(t[-1] - t[0])
    dHat = b * tObs
    dMin, fallback = dH_min(y, hmax)
    denom = GAMMA * hmax - dMin
    if not (denom > 0):
        return None
    e = dHat / denom
    return (clip01((dHat - dMin) / denom), f_v2(e), e, len(t), dHat, dMin)


def main():
    cat = {c['scenario_id']: c['scenario_class'] for c in json.load(open(CAT, encoding='utf-8'))}
    rows = []
    for d in sorted(os.listdir(ROOT)):
        rd = os.path.join(ROOT, d)
        if not os.path.isdir(rd):
            continue
        res = json.load(open(os.path.join(rd, 'result.json'), encoding='utf-8'))
        bundle = json.load(open(os.path.join(rd, 'bundle.json'), encoding='utf-8'))
        h = (res.get('verdicts') or {}).get('H_heap') or {}
        g1 = (res.get('channels') or {}).get('G1') or {}
        g2 = (res.get('channels') or {}).get('G2') or {}
        old_verdict = h.get('verdict')
        s_g1_meas = g1.get('S_g1')
        s_g2_meas = g2.get('S_g2') or 0.0
        # ветка B: union + v2 из полей result.json
        dHat, dMin, hMaxR = g1.get('deltaHatH'), g1.get('deltaHMin'), g1.get('hMaxR')
        if dHat is not None and dMin is not None and hMaxR:
            denomB = GAMMA * hMaxR - dMin
            eB = dHat / denomB if denomB > 0 else float('nan')
            sB = f_v2(eB) if denomB > 0 else float('nan')
        else:
            eB = sB = float('nan')
        # ветки C/D: Full-only + дедуп
        hmax = 512.0
        hs = bundle.get('heap') or []
        if hs and isinstance(hs[0].get('heapMaxMiB'), (int, float)) and hs[0]['heapMaxMiB'] > 0:
            hmax = float(hs[0]['heapMaxMiB'])
        T, Y = full_only_series(bundle)
        rCD = s_on_series(T, Y, hmax)
        rows.append(dict(
            sid=d, cls=cat.get(d, '?'), verdict=old_verdict,
            sA=s_g1_meas, sB=sB, s_g2=s_g2_meas,
            sC=None if rCD is None else rCD[0],
            sD=None if rCD is None else rCD[1],
            nFull=len(T),
        ))

    def alarm(s):
        return s is not None and not (isinstance(s, float) and np.isnan(s)) and s >= TRIGGER

    def pot(s_g1, s_g2):
        if s_g1 is None or (isinstance(s_g1, float) and np.isnan(s_g1)):
            s_g1 = 0.0
        return max(s_g1, s_g2) >= TRIGGER

    n_all = len(rows)
    no_full = [r for r in rows if r['nFull'] < 3]
    ok = [r for r in rows if r['nFull'] >= 3]

    print('=== Корпус v3: %d окон; Full-only ряд n>=3 доступен в %d; n_Full<3: %d ===' %
          (n_all, len(ok), len(no_full)))
    print('окна без Full-ряда (вердикты остаются за union-рядом):',
          [r['sid'] for r in no_full])
    print()
    print('=== Вердикт-аналог POTENTIAL (max(S_g1,S_g2)>=0.7) по веткам ===')
    for tag, key_g1 in [('A: измеренный (union+clip)', 'sA'),
                       ('B: union + v2', 'sB'),
                       ('C: Full-only + clip', 'sC'),
                       ('D: Full-only + v2', 'sD')]:
        cnt = sum(1 for r in ok if pot(r[key_g1], r['s_g2']))
        lo, hi = wilson(cnt, len(ok))
        print('%-28s тревог: %2d/%d  = %.3f [%.3f, %.3f]' % (tag, cnt, len(ok), cnt / len(ok), lo, hi))
    # фактические измеренные вердикты для сверки (все 100)
    fp_real = [r for r in rows if r['verdict'] == 'POTENTIAL_LEAK']
    print('%-28s тревог: %2d/%d  (фактически измеренные вердикты v3)' % ('A\' (измеренные):', len(fp_real), n_all))
    print()
    print('=== 14 FP-окон v3 по веткам (S_g1 в каждой; S_g2 для контекста) ===')
    print('%-12s %-22s %8s %8s %8s %8s %6s' % ('окно', 'класс', 'S_g2', 'A(clip)', 'B(v2)', 'C(FO+clip)', 'D(FO+v2)'))
    for r in sorted(rows, key=lambda r: r['sid']):
        if r['verdict'] != 'POTENTIAL_LEAK':
            continue
        fmt = lambda v: ('%8.3f' % v) if isinstance(v, (int, float)) and not np.isnan(v) else '     ---'
        print('%-12s %-22s %8.3f %s %s %s %s' %
              (r['sid'], r['cls'], r['s_g2'], fmt(r['sA']), fmt(r['sB']),
               fmt(r['sC']), fmt(r['sD'])))
    print()
    print('=== По-классно (окна с Full-рядом): тревоги ветки D (Full-only+v2) vs A ===')
    from collections import Counter, defaultdict
    clsA = Counter()
    clsD = Counter()
    tot = Counter()
    for r in ok:
        tot[r['cls']] += 1
        if pot(r['sA'], r['s_g2']):
            clsA[r['cls']] += 1
        if pot(r['sD'], r['s_g2']):
            clsD[r['cls']] += 1
    print('%-22s %5s %10s %10s' % ('класс', 'n', 'A(clip)', 'D(FO+v2)'))
    for cls in sorted(tot):
        print('%-22s %5d %10d %10d' % (cls, tot[cls], clsA[cls], clsD[cls]))
    print()
    print('=== Новые тревоги в тихих по A окнах (ложно-новые для веток B/C/D) ===')
    for tag, key in [('B', 'sB'), ('C', 'sC'), ('D', 'sD')]:
        new = [r['sid'] for r in ok if not pot(r['sA'], r['s_g2']) and pot(r[key], r['s_g2'])]
        print('%s: новых тревог %d: %s' % (tag, len(new), new))
    print()
    print('=== Чувствительность порога для ветки D (тревоги max(SD,Sg2)>=T) ===')
    for tr in (0.7, 0.6, 0.5):
        cnt = sum(1 for r in ok if max(r['sD'] if r['sD'] is not None else 0.0, r['s_g2']) >= tr)
        lo, hi = wilson(cnt, len(ok))
        print('T=%.1f: %2d/%d = %.3f [%.3f, %.3f]' % (tr, cnt, len(ok), cnt / len(ok), lo, hi))
    # сырые данные в json
    out = [dict(sid=r['sid'], cls=r['cls'], verdict=r['verdict'],
                sA=r['sA'], sB=r['sB'], sC=r['sC'], sD=r['sD'],
                sG2=r['s_g2'], nFull=r['nFull']) for r in rows]
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print('\nсырые данные: tools/v3_decompose_raw.json')


if __name__ == '__main__':
    main()
