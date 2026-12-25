#!/usr/bin/env python3
"""Анализ пилота на реальных утечках (heap/metaspace).

Считает:
  * TPR (доля обнаружения) по домену:
      - heap-утечки: успех = H_heap in {POTENTIAL_LEAK, HIGH_SUSPICION};
      - metaspace-утечки: успех = H_meta == META_SUSPICION;
  * НИЖНЮЮ одностороннюю 95% границу TPR (Клоппер–Пирсон, p_L) — это
    корректный аналог p_U для чувствительности;
  * FPR по benign-серии v7 (верхняя граница p_U) — матч-контроль;
  * разбивку по классам/типам/профилям роста;
  * по-сценарную таблицу (каналы, Q, Stage2, признаки ранней остановки).

Запуск:
  python tools/leak_analysis.py <leak_run_dir> [<leak_run_dir2> ...] \
      --benign runs/verify_20261203_140113 --out reports/fpr_experiment
"""
import glob
import json
import math
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CAT = os.path.join(REPO, 'catalog', 'index.json')

ALARM_HEAP = {'POTENTIAL_LEAK', 'HIGH_SUSPICION'}
ALARM_META = {'META_SUSPICION'}


def cp_lower(k, n, alpha=0.05):
    """Односторонняя нижняя граница Клоппера–Пирсона: Beta^{-1}(a; k, n-k+1)."""
    if n <= 0:
        return float('nan')
    if k <= 0:
        return 0.0
    from scipy.stats import beta
    return float(beta.ppf(alpha, k, n - k + 1))


def cp_upper(k, n, alpha=0.05):
    if n <= 0:
        return float('nan')
    if k >= n:
        return 1.0
    if k == 0:
        return 1 - alpha ** (1.0 / n)
    from scipy.stats import beta
    return float(beta.ppf(1 - alpha, k + 1, n - k))


def wilson_lower(k, n, z=1.959963984540054):
    if n == 0:
        return float('nan')
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - s) / d


def load_catalog():
    idx = json.load(open(CAT, encoding='utf-8'))
    m = {}
    for r in idx:
        m[r.get('scenario_id')] = r
    return m


def dom_of(rec):
    v = rec.get('expected_memory_domain')
    return set(v) if isinstance(v, list) else ({v} if v else set())


def load_results(roots):
    out = {}
    for root in roots:
        for f in sorted(glob.glob(os.path.join(root, '*', 'result.json'))):
            d = json.load(open(f, encoding='utf-8'))
            sid = d.get('scenarioId') or os.path.basename(os.path.dirname(f))
            out[sid] = {'result': d, 'path': f,
                        'root': os.path.dirname(os.path.dirname(f))}
    return out


def heap_alarm(res):
    return (res.get('verdicts') or {}).get('H_heap', {}).get('verdict') in ALARM_HEAP


def meta_alarm(res):
    return (res.get('verdicts') or {}).get('H_meta', {}).get('verdict') in ALARM_META


def early_stop_flag(root, sid):
    """Признак ранней остановки сценария: requests_total перестал расти задолго
    до конца записи (watchdog/конец сценария). Возвращает (flag, ratio)."""
    p = os.path.join(root, sid, 'bundle.json')
    if not os.path.isfile(p):
        return None, None
    try:
        b = json.load(open(p, encoding='utf-8'))
    except Exception:
        return None, None
    ss = b.get('stateStats') or []
    vals = [e.get('requests_total') for e in ss if e.get('requests_total') is not None]
    if len(vals) < 20:
        return None, None
    last_grow = 0
    for i in range(1, len(vals)):
        if vals[i] != vals[i - 1]:
            last_grow = i
    ratio = last_grow / (len(vals) - 1)
    return (ratio < 0.9), ratio


def main():
    argv = sys.argv[1:]
    roots, benign, outdir = [], [], os.path.join(REPO, 'reports', 'fpr_experiment')
    i = 0
    while i < len(argv):
        if argv[i] == '--benign':
            benign.append(argv[i + 1]); i += 2
        elif argv[i] == '--out':
            outdir = argv[i + 1]; i += 2
        else:
            roots.append(argv[i]); i += 1
    roots = [r if os.path.isabs(r) else os.path.join(REPO, r) for r in roots]
    benign = [r if os.path.isabs(r) else os.path.join(REPO, r) for r in benign]

    cat = load_catalog()
    res = load_results(roots)
    print('загружено result.json из leak-прогонов:', len(res))

    heap_ids = sorted(s for s, r in cat.items()
                      if s.startswith('LEAK') and dom_of(r) == {'heap'})
    meta_ids = sorted(s for s, r in cat.items()
                      if s.startswith('LEAK') and dom_of(r) == {'metaspace'})
    print('в корпусе: heap=%d, metaspace=%d' % (len(heap_ids), len(meta_ids)))

    rows = []
    missing = []
    for sid in heap_ids + meta_ids:
        if sid not in res:
            missing.append(sid)
            continue
        d = res[sid]['result']
        g1 = (d.get('channels') or {}).get('G1') or {}
        g2 = (d.get('channels') or {}).get('G2') or {}
        q = g1.get('Q') or {}
        dom = 'heap' if sid in heap_ids else 'metaspace'
        det = heap_alarm(d) if dom == 'heap' else meta_alarm(d)
        flag, ratio = early_stop_flag(res[sid]['root'], sid)
        rows.append({
            'scenario': sid, 'domain': dom,
            'class': cat[sid].get('scenario_class'),
            'growth': cat[sid].get('growth'),
            'leak_types': cat[sid].get('leak_types'),
            'detected': bool(det),
            'heap_verdict': (d.get('verdicts') or {}).get('H_heap', {}).get('verdict'),
            'meta_verdict': (d.get('verdicts') or {}).get('H_meta', {}).get('verdict'),
            'g1_status': g1.get('status'), 'nGc': g1.get('nGc'),
            'tObs': g1.get('tObs'), 'bH': g1.get('bH'),
            'deltaHatH': g1.get('deltaHatH'), 'deltaHMin': g1.get('deltaHMin'),
            'S_g1_v2': g1.get('S_g1_v2'),
            'q_state': q.get('ciState'), 'phi1': q.get('phi1'),
            'g2_status': g2.get('status'), 'S_g2': g2.get('S_g2'),
            'stage2': (d.get('stage2') or {}).get('reason'),
            'globalStatus': (d.get('dataQuality') or {}).get('globalStatus'),
            'early_stop': flag, 'req_grow_ratio': ratio,
        })

    def summarize(sel, label):
        n = len(sel)
        k = sum(1 for r in sel if r['detected'])
        return {
            'label': label, 'n': n, 'detected': k,
            'tpr': (k / n) if n else None,
            'p_L_95': cp_lower(k, n) if n else None,
            'wilson_L_95': wilson_lower(k, n) if n else None,
        }

    heap_rows = [r for r in rows if r['domain'] == 'heap']
    meta_rows = [r for r in rows if r['domain'] == 'metaspace']
    all_rows = heap_rows + meta_rows

    S_heap = summarize(heap_rows, 'heap')
    S_meta = summarize(meta_rows, 'metaspace')
    S_all = summarize(all_rows, 'heap+metaspace')

    print('\n=== TPR (обнаружение) ===')
    for s in (S_heap, S_meta, S_all):
        print('  %-15s n=%-3d k=%-3d TPR=%.3f  p_L(95%%)=%.3f  WilsonL=%.3f'
              % (s['label'], s['n'], s['detected'], s['tpr'] or 0,
                 s['p_L_95'] or 0, s['wilson_L_95'] or 0))

    # разбивка по классам/росту
    def by(key):
        g = defaultdict(list)
        for r in all_rows:
            g[str(r[key])].append(r)
        return {k: summarize(v, k) for k, v in sorted(g.items())}
    print('\nпо классам:')
    for c, s in by('class').items():
        print('  %-20s n=%-2d k=%-2d TPR=%.3f p_L=%.3f' % (c, s['n'], s['detected'], s['tpr'] or 0, s['p_L_95'] or 0))
    print('по профилю роста:')
    for c, s in by('growth').items():
        print('  %-16s n=%-2d k=%-2d TPR=%.3f p_L=%.3f' % (c, s['n'], s['detected'], s['tpr'] or 0, s['p_L_95'] or 0))

    # FPR по benign
    fpr = None
    if benign:
        b = load_results(benign)
        bn = len(b)
        bk = sum(1 for d in b.values() if heap_alarm(d['result']) or meta_alarm(d['result']))
        fpr = {'n': bn, 'k': bk, 'fpr': bk / bn if bn else None,
               'p_U_95': cp_upper(bk, bn), 'fp': sorted(
                   s for s, d in b.items() if heap_alarm(d['result']) or meta_alarm(d['result']))}
        print('\n=== FPR (benign, матч-контроль) ===')
        print('  n=%d k=%d FPR=%.3f p_U(95%%)=%.3f FP=%s'
              % (bn, bk, fpr['fpr'], fpr['p_U_95'], fpr['fp']))

    # ранние остановки
    stopped = [r['scenario'] for r in all_rows if r['early_stop']]
    print('\nранняя остановка нагрузки (watchdog/конец сценария): %d: %s'
          % (len(stopped), stopped))

    print('\n=== недetected heap (первые 25) ===')
    miss = [r for r in heap_rows if not r['detected']]
    for r in miss[:25]:
        print('  %-11s %-20s S_g1v2=%.3f nGc=%-3s G1=%s q=%s G2=%s/%s stage2=%s earlyStop=%s'
              % (r['scenario'], r['class'], r['S_g1_v2'] or 0, r['nGc'], r['g1_status'],
                 r['q_state'], r['g2_status'], r['S_g2'], r['stage2'], r['early_stop']))

    if outdir:
        os.makedirs(outdir, exist_ok=True)
        doc = {
            'note': 'TPR по метке корпуса; p_L — нижняя 95% CP; FPR — верхняя 95% CP',
            'heap': S_heap, 'metaspace': S_meta, 'combined': S_all,
            'by_class': by('class'), 'by_growth': by('growth'),
            'fpr_benign': fpr, 'missing': missing,
            'early_stop': stopped,
            'rows': rows,
        }
        with open(os.path.join(outdir, 'leak_summary_v8.json'), 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
        print('\nзаписано: %s' % os.path.join(outdir, 'leak_summary_v8.json'))
    return 0


if __name__ == '__main__':
    sys.exit(main())