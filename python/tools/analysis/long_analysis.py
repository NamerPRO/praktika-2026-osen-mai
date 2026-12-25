#!/usr/bin/env python3
"""Анализ длинного онлайн-прогона (1800 с) для LONG_RESULT-v7.md.

Считает по каждому окну G1: nGc, tObs, статус, seriesPriority, Q-поля
(ciState, phi1, inflate, ciBL/ciBU), причины Q-недостаточности; G2-статус;
вердикт. Агрегирует: распределение Full-точек, ДИ в МиБ (ciBL/ciBU * tObs)
и их ширину относительно ±deltaHMin, причины недостаточности, FPR.
Сравнивает с базовой серией (v6, 480 с): переходы DEGRADED→VALID.

Запуск:
  python tools/long_analysis.py <run1800> [--base <run480> ...] [--out DIR]
"""
import glob
import json
import math
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, 'scripts'))
try:
    import fpr_bound as fb
    def _cp(k, n, alpha=0.05):
        return fb.clopper_pearson_upper(k, n, alpha)
except Exception:  # scipy/mpmath не обязательны
    def _cp(k, n, alpha=0.05):
        if n == 0:
            return float('nan')
        if k == 0:
            return 1 - alpha ** (1.0 / n)
        from scipy.stats import beta
        return float(beta.ppf(1 - alpha, k + 1, n - k))


ALARM = {'POTENTIAL_LEAK', 'HIGH_SUSPICION'}


def load_run(root):
    rows = []
    for f in sorted(glob.glob(os.path.join(root, '*', 'result.json'))):
        d = json.load(open(f, encoding='utf-8'))
        g = (d.get('channels') or {}).get('G1') or {}
        g2 = (d.get('channels') or {}).get('G2') or {}
        q = g.get('Q') or {}
        rows.append({
            'scenario': d.get('scenarioId') or os.path.basename(os.path.dirname(f)),
            'class': d.get('scenarioClass'),
            'g1_status': g.get('status'),
            'priority': g.get('seriesPriority'),
            'nGc': g.get('nGc'), 'tObs': g.get('tObs'),
            'bH': g.get('bH'), 'deltaHMin': g.get('deltaHMin'),
            'S_g1': g.get('S_g1'), 'S_g1_v2': g.get('S_g1_v2'),
            'q_state': q.get('ciState'), 'phi1': q.get('phi1'),
            'inflate': q.get('inflate'),
            'ciBL': q.get('ciBL'), 'ciBU': q.get('ciBU'),
            'maxGap': q.get('maxGapSec'),
            'g2_status': g2.get('status'),
            'verdict': (d.get('verdicts') or {}).get('H_heap', {}).get('verdict'),
            'meta': (d.get('verdicts') or {}).get('H_meta', {}).get('verdict'),
            'labels': g.get('labels') or [],
        })
    return rows


def ci_mib(r):
    if r['ciBL'] is None or r['ciBU'] is None or not r['tObs']:
        return None, None
    return r['ciBL'] * r['tObs'], r['ciBU'] * r['tObs']


def insuff_reason(r):
    if r['q_state'] != 'INSUFFICIENT_FOR_INFERENCE':
        return None
    if 'CI_DEGENERATE' in r['labels']:
        return 'CI_DEGENERATE'
    if (r['nGc'] or 0) < 6:
        return 'N_LT_6'
    return 'OTHER'


def is_fp(r):
    return r['verdict'] in ALARM or r['meta'] == 'META_SUSPICION'


def agg(rows):
    n = len(rows)
    nGc = [r['nGc'] for r in rows if r['nGc'] is not None]
    phi = [r['phi1'] for r in rows if r['phi1'] is not None]
    infl = [r['inflate'] for r in rows if r['inflate'] is not None]
    fpr = sum(1 for r in rows if is_fp(r))
    # ДИ
    widths = []
    growth = flat = decline = unresolved = 0
    for r in rows:
        lo, hi = ci_mib(r)
        if lo is None:
            continue
        widths.append(hi - lo)
        floor = r['deltaHMin'] if r['deltaHMin'] is not None else 0.0
        if lo > floor:
            growth += 1
        elif hi < -floor:
            decline += 1
        elif lo >= -floor and hi <= floor:
            flat += 1
        else:
            unresolved += 1
    per_class = {}
    for r in rows:
        c = r['class'] or '?'
        per_class.setdefault(c, [0, 0])
        per_class[c][1] += 1
        per_class[c][0] += 1 if is_fp(r) else 0
    reasons = [x for x in (insuff_reason(r) for r in rows) if x]
    return {
        'n': n,
        'fp': fpr, 'fpr': fpr / n if n else None,
        'cp_upper': _cp(fpr, n) if n else None,
        'fp_scenarios': sorted(r['scenario'] for r in rows if is_fp(r)),
        'g1_status': dict(Counter(r['g1_status'] for r in rows)),
        'g2_status': dict(Counter(r['g2_status'] for r in rows)),
        'priority': dict(Counter(r['priority'] for r in rows)),
        'q_state': dict(Counter(r['q_state'] for r in rows)),
        'q_insuff_reason': dict(Counter(reasons)),
        'nGc': {'min': min(nGc) if nGc else None,
                'median': _median(nGc), 'max': max(nGc) if nGc else None,
                'hist': dict(Counter(nGc))},
        'phi1': {'median': _median(phi),
                 'min': min(phi) if phi else None, 'max': max(phi) if phi else None},
        'inflate': {'median': _median(infl),
                    'max': max(infl) if infl else None},
        'ci_mib_width': {'median': _median(widths),
                         'max': max(widths) if widths else None},
        'ci_regime': {'growth': growth, 'decline': decline,
                      'flat': flat, 'unresolved': unresolved},
        'per_class': per_class,
    }


def _median(a):
    a = [v for v in a if v is not None]
    if not a:
        return None
    a = sorted(a)
    n = len(a)
    return a[n // 2] if n % 2 else 0.5 * (a[n // 2 - 1] + a[n // 2])


def main():
    argv = sys.argv[1:]
    outdir = os.path.join(REPO, 'reports', 'fpr_experiment')
    roots, bases, i = [], [], 0
    while i < len(argv):
        if argv[i] == '--out':
            outdir = argv[i + 1]; i += 2
        elif argv[i] == '--base':
            bases.append(argv[i + 1]); i += 2
        else:
            roots.append(argv[i]); i += 1
    roots = [r if os.path.isabs(r) else os.path.join(REPO, r) for r in roots]
    bases = [r if os.path.isabs(r) else os.path.join(REPO, r) for r in bases]
    if not roots:
        print('укажите каталог прогона 1800 с', file=sys.stderr)
        return 2

    all_rows = []
    for r in roots:
        all_rows.extend(load_run(r))
    by_scn = {r['scenario']: r for r in all_rows}
    A = agg(all_rows)

    print('=== v7 (1800 с): n=%d ===' % A['n'])
    print('  G1 status:', A['g1_status'])
    print('  G2 status:', A['g2_status'])
    print('  seriesPriority:', A['priority'])
    print('  nGc: min=%s median=%s max=%s' % (A['nGc']['min'], A['nGc']['median'], A['nGc']['max']))
    print('  nGc hist:', dict(sorted(A['nGc']['hist'].items())))
    print('  Q ciState:', A['q_state'])
    print('  Q недостаточность:', A['q_insuff_reason'])
    print('  phi1: median=%.3f  inflate median=%.2f' % (A['phi1']['median'], A['inflate']['median']))
    print('  ДИ ширина (МиБ): median=%.2f max=%.2f' % (A['ci_mib_width']['median'], A['ci_mib_width']['max']))
    print('  ДИ режим:', A['ci_regime'])
    print('  FPR: k=%d/%d=%.4f p_U=%.4f FP=%s'
          % (A['fp'], A['n'], A['fpr'], A['cp_upper'], A['fp_scenarios']))

    base_rows = []
    for b in bases:
        base_rows.extend(load_run(b))
    comp = None
    if base_rows:
        bmap = {r['scenario']: r for r in base_rows}
        B = agg(base_rows)
        print('\n=== база (480 с): n=%d ===' % B['n'])
        print('  G1 status:', B['g1_status'])
        print('  Q ciState:', B['q_state'])
        print('  FPR: k=%d/%d=%.4f' % (B['fp'], B['n'], B['fpr']))
        common = sorted(set(bmap) & set(by_scn))
        trans = Counter()
        ngc_pair = []
        qtrans = Counter()
        vtrans = Counter()
        for w in common:
            a, b = by_scn[w], bmap[w]
            trans[(b['g1_status'], a['g1_status'])] += 1
            qtrans[(b['q_state'], a['q_state'])] += 1
            vtrans[(b['verdict'], a['verdict'])] += 1
            if b['nGc'] is not None and a['nGc'] is not None:
                ngc_pair.append((b['nGc'], a['nGc']))
        print('\n=== переходы 480→1800 (n=%d) ===' % len(common))
        print('  G1 status:', dict(trans))
        print('  Q:', dict(qtrans))
        print('  вердикт:', dict(vtrans))
        ratios = [b / a for a, b in ngc_pair if a and a > 0]
        print('  nGc 480→1800: median ratio=%.2f (ожидаемо ~3.75 = 1800/480)'
              % (_median(ratios) or 0))
        comp = {'n_common': len(common),
                'g1_status_transition': {'%s->%s' % k: v for k, v in trans.items()},
                'q_transition': {'%s->%s' % k: v for k, v in qtrans.items()},
                'verdict_transition': {'%s->%s' % k: v for k, v in vtrans.items()},
                'ngc_ratio_median': _median(ratios)}

    if outdir:
        os.makedirs(outdir, exist_ok=True)
        doc = {'n1800': A, 'base': agg(base_rows) if base_rows else None,
               'comparison': comp,
               'runs': [{k: r[k] for k in ('scenario', 'class', 'g1_status',
                                           'nGc', 'tObs', 'q_state', 'phi1',
                                           'inflate', 'ciBL', 'ciBU',
                                           'deltaHMin', 'verdict', 'meta')}
                        for r in all_rows]}
        with open(os.path.join(outdir, 'long_summary_v7.json'), 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
        print('\nзаписано: %s' % os.path.join(outdir, 'long_summary_v7.json'))
    return 0


if __name__ == '__main__':
    sys.exit(main())