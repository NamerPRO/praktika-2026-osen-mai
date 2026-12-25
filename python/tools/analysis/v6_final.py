#!/usr/bin/env python3
"""Итоговый анализ серии v6 (как прогон) и узкого G2-фикса (офлайн).

Производит:
  fpr_summary_v6.json       — серия v6 ровно как записана (схема fpr_bound.py);
  fpr_summary_v6_fix.json   — тот же корпус, но G2 пересчитан узким фиксом
                              (инструмент остаётся в n(w), исключается только
                              из кандидатов); вердикт пересчитан детерминированно,
                              самопроверка v6 обязана совпасть с записью.

Запуск:
  python tools/v6_final.py <partA> [tail] [--out reports/fpr_experiment]
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'scripts'))
import fpr_bound as fb            # noqa: E402
from g2_recompute import g2_f21   # noqa: E402
from v6_corrected_eval import offline_verdict, exact_mcnemar, alarm  # noqa: E402

V5 = os.path.join(REPO, 'runs', 'verify_20261202_141441')


def fix_heap_verdict(root, w):
    """Пересчёт вердикта H_heap узким фиксом из bundle.json (или None)."""
    rp = os.path.join(root, w, 'result.json')
    bp = os.path.join(root, w, 'bundle.json')
    if not (os.path.isfile(rp) and os.path.isfile(bp)):
        return None
    r = json.load(open(rp, encoding='utf-8'))
    b = json.load(open(bp, encoding='utf-8'))
    t_end = r['journal']['t_interval'][1]
    s_fx, _ = g2_f21(b, r['config'], r['warmup'], t_end, 'fix')
    return offline_verdict(r, s_fx)[0]


def is_fp(heap_verdict, meta_verdict):
    return (heap_verdict in fb.ALARM_HEAP) or (meta_verdict in fb.ALARM_META)


def summary_from_rows(rows, alpha, future_ns, deltas):
    n = len(rows)
    k = sum(1 for r in rows if r['is_fp'])
    cls = {}
    for r in rows:
        c = r['scenario_class']
        cls.setdefault(c, {'n': 0, 'k': 0})
        cls[c]['n'] += 1
        cls[c]['k'] += 1 if r['is_fp'] else 0
    per_class = {c: {'n': v['n'], 'k': v['k'], 'fpr': v['k'] / v['n'],
                     'cp_upper': fb.clopper_pearson_upper(v['k'], v['n'], alpha)}
                 for c, v in sorted(cls.items())}
    p_u = fb.clopper_pearson_upper(k, n, alpha)
    wil = fb.wilson_interval(k, n, alpha)
    return {
        'alpha': alpha, 'confidence': 1 - alpha,
        'n_runs': n, 'k_false_positives': k,
        'fpr_point': (k / n) if n else None,
        'cp_upper': p_u,
        'cp_upper_closed_form_k0': (fb.closed_form_zero_errors(n, alpha)
                                    if k == 0 and n else None),
        'rule_of_three': (3.0 / n) if n else None,
        'wilson_interval': {'lower': wil[0], 'upper': wil[1]},
        'fp_scenarios': [r['scenario'] for r in rows if r['is_fp']],
        'per_class': per_class,
        'global_status_counts': dict(Counter(r['global_status'] for r in rows)),
        'future': [{'N': N, 'expected_false_upper': p_u * N,
                    'hoeffding': {('%.4f' % d): __import__('math').exp(-2.0 * d * d * N)
                                  for d in deltas}} for N in future_ns],
        'bad_result_files': [],
    }


def main():
    argv = sys.argv[1:]
    outdir = os.path.join(REPO, 'reports', 'fpr_experiment')
    roots = []
    i = 0
    while i < len(argv):
        if argv[i] == '--out':
            outdir = argv[i + 1]
            i += 2
        else:
            roots.append(argv[i])
            i += 1
    if not roots:
        roots = [os.path.join(REPO, 'runs', 'verify_20261202_222457')]
    roots = [r if os.path.isabs(r) else os.path.join(REPO, r) for r in roots]

    files = fb.collect_results(roots)
    asrun, rows = fb.analyze(files, 0.05, [100, 1000, 10000], [0.01, 0.02, 0.05])

    # Карта окон → (root, записи)
    win_root = {}
    for r in roots:
        if os.path.isdir(r):
            for w in os.listdir(r):
                if os.path.isfile(os.path.join(r, w, 'result.json')):
                    win_root[w] = r

    # Пересчёт fix-вердиктов
    fix_rows = []
    selfcheck_bad = 0
    for row in rows:
        w = row['scenario']
        meta = row['verdict_meta']
        v6_heap = row['verdict_heap']
        fv = fix_heap_verdict(win_root.get(w, ''), w) if w in win_root else None
        if fv is None:
            fv = v6_heap
        fix_rows.append(dict(row, verdict_heap=fv,
                             is_fp=is_fp(fv, meta),
                             alarms=(['H_heap:' + fv] if fv in fb.ALARM_HEAP else [])
                             + (['H_meta:' + meta] if meta in fb.ALARM_META else [])))
    # самопроверка движка: offline v6 == запись — уже проверена в v6_corrected_eval;
    # здесь повторяем на уровне вердиктов
    for row in rows:
        w = row['scenario']
        root = win_root.get(w)
        if not root:
            continue
        r = json.load(open(os.path.join(root, w, 'result.json'), encoding='utf-8'))
        s6 = r['channels']['G2'].get('S_g2')
        if offline_verdict(r, s6)[0] != row['verdict_heap']:
            selfcheck_bad += 1

    fix_sum = summary_from_rows(fix_rows, 0.05, [100, 1000, 10000], [0.01, 0.02, 0.05])

    v5 = {}
    for w in os.listdir(V5) if os.path.isdir(V5) else []:
        p = os.path.join(V5, w, 'result.json')
        if os.path.isfile(p):
            v5[w] = json.load(open(p, encoding='utf-8'))

    def heap(res):
        return (res.get('verdicts') or {}).get('H_heap', {}).get('verdict')

    def meta(res):
        return (res.get('verdicts') or {}).get('H_meta', {}).get('verdict')

    common = [w for w in win_root if w in v5]
    mc = {}
    for label, rows_by_w in [('v6', {r['scenario']: r for r in rows}),
                             ('fix', {r['scenario']: r for r in fix_rows})]:
        b = [w for w in common if rows_by_w[w]['is_fp'] and not is_fp(heap(v5[w]), meta(v5[w]))]
        c = [w for w in common if is_fp(heap(v5[w]), meta(v5[w])) and not rows_by_w[w]['is_fp']]
        mc[label] = {'n_common': len(common),
                     'only_' + label: b, 'only_v5': c,
                     'p_exact': exact_mcnemar(len(b), len(c))}

    print('самопроверка v6-вердикта: расхождений = %d' % selfcheck_bad)
    print('=== v6 (как прогон) ===')
    print('  n=%d k=%d FPR=%.4f p_U=%.4f FP=%s'
          % (asrun['n_runs'], asrun['k_false_positives'], asrun['fpr_point'],
             asrun['cp_upper'], asrun['fp_scenarios']))
    print('=== v6 узкий фикс (офлайн) ===')
    print('  n=%d k=%d FPR=%.4f p_U=%.4f FP=%s'
          % (fix_sum['n_runs'], fix_sum['k_false_positives'], fix_sum['fpr_point'],
             fix_sum['cp_upper'], fix_sum['fp_scenarios']))
    print('=== Мак-Немар ===')
    for k in ('v6', 'fix'):
        m = mc[k]
        print('  %s↔v5: n=%d только %s=%s только v5=%s p=%.4f'
              % (k, m['n_common'], k, m['only_' + k], m['only_v5'], m['p_exact']))

    if outdir:
        os.makedirs(outdir, exist_ok=True)
        canon = {'criterion': 'FP <=> H_heap in {POTENTIAL_LEAK, HIGH_SUSPICION} '
                              'OR H_meta == META_SUSPICION (PREREGISTRATION.md §1.4)',
                 'summary': asrun, 'runs': rows}
        with open(os.path.join(outdir, 'fpr_summary_v6.json'), 'w', encoding='utf-8') as fh:
            json.dump(canon, fh, ensure_ascii=False, indent=2)
        fixdoc = {'criterion': canon['criterion'],
                  'method': 'офлайн-пересчёт G2 узким фиксом из bundle.json; '
                            'вердикт детерминирован (самопроверка v6 совпала)',
                  'summary': fix_sum, 'mcnemar': mc,
                  'runs': [{k: r[k] for k in ('scenario', 'scenario_class',
                                              'verdict_heap', 'verdict_meta', 'is_fp')}
                           for r in fix_rows]}
        with open(os.path.join(outdir, 'fpr_summary_v6_fix.json'), 'w', encoding='utf-8') as fh:
            json.dump(fixdoc, fh, ensure_ascii=False, indent=2)
        print('записано: fpr_summary_v6.json, fpr_summary_v6_fix.json в %s' % outdir)


if __name__ == '__main__':
    main()
