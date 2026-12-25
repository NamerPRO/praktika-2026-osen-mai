#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Верхняя граница FPR детектора по Клопперу–Пирсону (EXPERIMENT_DESCRIPTION.md).

Читает ``result.json`` здоровых (benign) прогонов, применяет ПРЕДРЕГИСТРИРОВАННЫЙ
run-level критерий ложного срабатывания (§20.5 Final2.md; см.
``reports/fpr_experiment/PREREGISTRATION.md``):

    FP <=> verdict_H_heap in {POTENTIAL_LEAK, HIGH_SUSPICION}
          or verdict_H_meta == META_SUSPICION

и вычисляет:

* k, n и точечную FPR = k/n;
* точную верхнюю границу Клоппера–Пирсона
  p_U = Beta^{-1}(1-alpha; k+1, n-k)  (при k=0 вырождается в 1-alpha^(1/n),
  «правило трёх» 3/n — контрольное значение из §20.8);
* по-классные FPR_c с теми же границами (по-классность обязательна, §20.5);
* демонстрацию теоремы: E[N_false] <= p_U * N для N из --future-n и
  границу Хёффдинга P(N_false >= (p_U+delta)N) <= exp(-2*delta^2*N).

Кросс-проверки чисел: замкнутая форма при k=0 и независимый расчёт через
``mpmath.betainc`` (если установлен). Справочно печатается интервал Вильсона
(§20.8 упоминает его как ориентир).

Примеры:
    python scripts/fpr_bound.py --results runs/verify_<ts> --out-dir reports/fpr_experiment
    python scripts/fpr_bound.py --selftest
"""

import argparse
import glob
import json
import math
import os
import sys

ALARM_HEAP = ('POTENTIAL_LEAK', 'HIGH_SUSPICION')
ALARM_META = ('META_SUSPICION',)
HEAP_ALARM_STATUSES = ('OK', 'INSUFFICIENT_DATA', 'THRESHOLD_RANGE_INVALID')


# --------------------------------------------------------------------- утилиты

def load_json(path):
    with open(path, 'r', encoding='utf-8') as fh:
        return json.load(fh)


def collect_results(paths):
    """Те же правила обхода, что в report_summary.py: файл / каталог / glob."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            files.extend(sorted(glob.glob(os.path.join(p, '**', 'result.json'),
                                          recursive=True)))
        elif os.path.isfile(p):
            files.append(p)
        else:
            files.extend(sorted(glob.glob(p, recursive=True)))
    seen = set()
    out = []
    for f in files:
        a = os.path.abspath(f)
        if a not in seen:
            seen.add(a)
            out.append(a)
    return out


def is_false_positive(result):
    """Предрегистрированный критерий FP (PREREGISTRATION.md §1.4)."""
    verdicts = result.get('verdicts') or {}
    heap = (verdicts.get('H_heap') or {}).get('verdict')
    meta = (verdicts.get('H_meta') or {}).get('verdict')
    alarms = []
    if heap in ALARM_HEAP:
        alarms.append('H_heap:' + heap)
    if meta in ALARM_META:
        alarms.append('H_meta:' + meta)
    return alarms


# ------------------------------------------------------------- границы и MSE

def clopper_pearson_upper(k, n, alpha):
    """Точная верхняя граница (1-alpha) для биномиальной доли.

    p_U = Beta^{-1}(1-alpha; k+1, n-k). Использует scipy (точный ppf);
    при отсутствии scipy — mpmath; при отсутствии обоих — бisection по
    непрерывной дроби для регуляризованной неполной бета-функции.
    """
    if n <= 0:
        return float('nan')
    if k >= n:
        return 1.0
    try:
        from scipy.stats import beta as _beta
        return float(_beta.ppf(1.0 - alpha, k + 1, n - k))
    except ImportError:
        pass
    try:
        import mpmath as mp
        target = 1.0 - alpha

        def cpf(p):
            return float(mp.betainc(k + 1, n - k, 0, p, regularized=True)) - target

        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2.0
            if cpf(mid) < 0:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2.0
    except ImportError:
        pass
    # fallback без внешних библиотек: неполная бета через непрерывную дробь
    # Лентца (NR 6.4) + бисекция.
    def betacf(a, b, x):
        tiny, eps = 1e-300, 3e-16
        qab, qap, qam = a + b, a + 1.0, a - 1.0
        c, d = 1.0, 1.0 - qab * x / qap
        if abs(d) < tiny:
            d = tiny
        d = 1.0 / d
        h = d
        for m in range(1, 300):
            m2 = 2 * m
            aa = m * (b - m) * x / ((qam + m2) * (a + m2))
            d = 1.0 + aa * d
            if abs(d) < tiny:
                d = tiny
            c = 1.0 + aa / c
            if abs(c) < tiny:
                c = tiny
            d = 1.0 / d
            h *= d * c
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
            d = 1.0 + aa * d
            if abs(d) < tiny:
                d = tiny
            c = 1.0 + aa / c
            if abs(c) < tiny:
                c = tiny
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < eps:
                break
        return h

    def betainc_reg(a, b, x):
        lbeta = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b))
        front = math.exp(lbeta + a * math.log(x if x > 0 else 1e-300)
                         + b * math.log1p(-x))
        if x < (a + 1.0) / (a + b + 2.0):
            return front * betacf(a, b, x) / a
        return 1.0 - betainc_reg(b, a, 1.0 - x)

    target = 1.0 - alpha
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if betainc_reg(k + 1, n - k, mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def closed_form_zero_errors(n, alpha):
    """k = 0: p_U = 1 - alpha^(1/n) (совпадает с Beta^{-1}(1-alpha;1,n))."""
    return 1.0 - alpha ** (1.0 / n)


def wilson_interval(k, n, alpha):
    """Интервал Вильсона — справочно (§20.8 упоминает как ориентир)."""
    if n == 0:
        return (float('nan'), float('nan'))
    z = {0.05: 1.959963984540054, 0.01: 2.5758293035489004,
         0.10: 1.6448536269514722}.get(round(alpha, 2))
    if z is None:
        # аппроксимация quantile нормального распределения (Acklam)
        p, q = 1.0 - alpha / 2.0, alpha / 2.0
        a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
             1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
        b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
             6.680131188771972e+01, -1.328068155288572e+01]
        c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
             -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
        d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
             3.754408661907416e+00]
        if p < 0.02425:
            q1 = math.sqrt(-2 * math.log(q))
            z = (((((c[0] * q1 + c[1]) * q1 + c[2]) * q1 + c[3]) * q1 + c[4]) * q1 + c[5]) / \
                ((((d[0] * q1 + d[1]) * q1 + d[2]) * q1 + d[3]) * q1 + 1.0)
        elif p <= 0.97575:
            q1 = p - 0.5
            r = q1 * q1
            z = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q1 / \
                (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + b[5])
        else:
            q1 = math.sqrt(-2 * math.log(1.0 - p))
            z = -(((((c[0] * q1 + c[1]) * q1 + c[2]) * q1 + c[3]) * q1 + c[4]) * q1 + c[5]) / \
                ((((d[0] * q1 + d[1]) * q1 + d[2]) * q1 + d[3]) * q1 + 1.0)
    phat = k / n
    denom = 1.0 + z * z / n
    centre = phat + z * z / (2 * n)
    spread = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n))
    return ((centre - spread) / denom, (centre + spread) / denom)


def mpmath_crosscheck(k, n, alpha):
    """Независимая проверка через mpmath (None, если библиотеки нет)."""
    try:
        import mpmath as mp
    except ImportError:
        return None
    if k >= n:
        return 1.0
    target = 1.0 - alpha
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        f = float(mp.betainc(k + 1, n - k, 0, mid, regularized=True))
        if f < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --------------------------------------------------------------------- отчёт

def analyze(files, alpha, future_ns, deltas):
    rows = []
    for f in files:
        try:
            r = load_json(f)
        except Exception as e:  # битый json не должен ронять весь анализ
            rows.append({'path': f, 'error': str(e)})
            continue
        alarms = is_false_positive(r)
        # В население входят ТОЛЬКО здоровые запуски (PREREGISTRATION.md §1.3):
        # всё, что не benign, исключается и протоколируется, а не смешивается.
        stype = r.get('scenarioType')
        rows.append({
            'path': os.path.abspath(f),
            'scenario': r.get('scenarioId') or '?',
            'scenario_type': stype,
            'scenario_class': r.get('scenarioClass') or '?',
            'verdict_heap': (r.get('verdicts') or {}).get('H_heap', {}).get('verdict'),
            'verdict_meta': (r.get('verdicts') or {}).get('H_meta', {}).get('verdict'),
            'global_status': (r.get('dataQuality') or {}).get('globalStatus'),
            'is_fp': bool(alarms),
            'alarms': alarms,
            'excluded_non_benign': stype != 'benign',
        })
    ok = [r for r in rows if 'error' not in r]
    excluded = [r for r in ok if r['excluded_non_benign']]
    ok = [r for r in ok if not r['excluded_non_benign']]
    n = len(ok)
    k = sum(1 for r in ok if r['is_fp'])
    classes = {}
    for r in ok:
        c = r['scenario_class']
        classes.setdefault(c, {'n': 0, 'k': 0})
        classes[c]['n'] += 1
        if r['is_fp']:
            classes[c]['k'] += 1
    per_class = {}
    for c in sorted(classes):
        kc, nc = classes[c]['k'], classes[c]['n']
        per_class[c] = {
            'n': nc, 'k': kc, 'fpr': kc / nc,
            'cp_upper': clopper_pearson_upper(kc, nc, alpha),
        }

    p_u = clopper_pearson_upper(k, n, alpha)
    wil = wilson_interval(k, n, alpha)
    mp_check = mpmath_crosscheck(k, n, alpha)
    summary = {
        'alpha': alpha,
        'confidence': 1.0 - alpha,
        'n_runs': n,
        'k_false_positives': k,
        'fpr_point': (k / n) if n else None,
        'cp_upper': p_u,
        'cp_upper_closed_form_k0': (closed_form_zero_errors(n, alpha)
                                    if k == 0 and n > 0 else None),
        'cp_upper_mpmath_crosscheck': mp_check,
        'rule_of_three': (3.0 / n) if n else None,
        'wilson_interval': {'lower': wil[0], 'upper': wil[1]},
        'fp_scenarios': [r['scenario'] for r in ok if r['is_fp']],
        'per_class': per_class,
        'excluded_non_benign': [r['scenario'] for r in excluded],
        'global_status_counts': _counts(r['global_status'] for r in ok),
        'future': [
            {
                'N': N,
                'expected_false_upper': p_u * N,
                'hoeffding': {('%.4f' % d): math.exp(-2.0 * d * d * N) for d in deltas},
            }
            for N in future_ns
        ],
        'bad_result_files': [r['path'] for r in rows if 'error' in r],
    }
    return summary, [r for r in rows if 'error' not in r]


def _counts(values):
    out = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def print_report(summary):
    n, k = summary['n_runs'], summary['k_false_positives']
    print('Здоровых запусков n = %d; ложных срабатываний k = %d' % (n, k))
    if n:
        print('Точечная FPR = %g' % (k / n))
    print('Верхняя граница Клоппера–Пирсона (1-a=%.2f): p_U = %.6f'
          % (summary['confidence'], summary['cp_upper']))
    if summary['cp_upper_closed_form_k0'] is not None:
        print('  контроль (k=0, замкнутая форма 1-a^(1/n)) = %.6f'
              % summary['cp_upper_closed_form_k0'])
    if summary['cp_upper_mpmath_crosscheck'] is not None:
        print('  контроль (mpmath.betainc)                   = %.6f'
              % summary['cp_upper_mpmath_crosscheck'])
    if summary['rule_of_three'] is not None:
        print('  справочно «правило трёх» 3/n               = %.4f'
              % summary['rule_of_three'])
    w = summary['wilson_interval']
    print('  справочно интервал Вильсона               = [%.6f, %.6f]'
          % (w['lower'], w['upper']))
    print('globalStatus: %s' % json.dumps(summary['global_status_counts'],
                                          ensure_ascii=False))
    if summary['excluded_non_benign']:
        print('Исключено (не benign): %d шт.: %s'
              % (len(summary['excluded_non_benign']),
                 ', '.join(summary['excluded_non_benign'])))
    if summary['fp_scenarios']:
        print('FP-сценарии: %s' % ', '.join(summary['fp_scenarios']))
    print('')
    print('По-классно (§20.5):')
    print('  %-24s %4s %4s %8s %10s' % ('class', 'n_c', 'k_c', 'FPR_c', 'CP_upper'))
    for c, d in summary['per_class'].items():
        print('  %-24s %4d %4d %8.4f %10.6f'
              % (c, d['n'], d['k'], d['fpr'], d['cp_upper']))
    print('')
    print('Теорема (E[N_false] <= p_U * N; Хёффдинг при тех же условиях):')
    for f in summary['future']:
        print('  N=%-6d E[N_false] <= %-9.4g  hoeffding: %s'
              % (f['N'], f['expected_false_upper'],
                 '  '.join('d=%s -> %.4g' % (d, p)
                           for d, p in sorted(f['hoeffding'].items()))))


def selftest():
    """Проверка граничных значений против эталонов."""
    failures = []

    def check(name, got, ref, tol=1e-9):
        okk = abs(got - ref) <= tol * max(1.0, abs(ref))
        print('%-46s %s (got %.10g, ref %.10g)'
              % (name, 'OK' if okk else 'FAIL', got, ref))
        if not okk:
            failures.append(name)

    # k=0: замкнутая форма и «правило трёх» (§20.8)
    check('CP(n=100,k=0) vs 1-a^(1/n)',
          clopper_pearson_upper(0, 100, 0.05), closed_form_zero_errors(100, 0.05))
    check('CP(n=100,k=0) ~ 3/n (ослабл.)',
          clopper_pearson_upper(0, 100, 0.05), 3.0 / 100, tol=0.05)
    # эталон: 1-0.05^(1/100)
    ref = 1.0 - 0.05 ** 0.01
    check('CP(n=100,k=0) точное значение', clopper_pearson_upper(0, 100, 0.05), ref)
    # k=n => 1.0; k>0 симметрия отношений с mpmath
    check('CP(n=20,k=20) = 1', clopper_pearson_upper(20, 20, 0.05), 1.0)
    mp = mpmath_crosscheck(1, 20, 0.05)
    if mp is not None:
        check('CP(n=20,k=1) vs mpmath', clopper_pearson_upper(1, 20, 0.05), mp)
    # Wilson: известное значение 0/20 нижняя граница 0, верхняя ~0.1614
    lo, hi = wilson_interval(0, 20, 0.05)
    check('Wilson(0,20) lower=0', lo, 0.0)
    check('Wilson(0,20) upper ~ 0.1614', hi, 0.161397, tol=1e-3)
    # критерий FP на минималках
    r = {'verdicts': {'H_heap': {'verdict': 'NO_INDICATION'},
                      'H_meta': {'verdict': 'NO_INDICATION'}}}
    assert not is_false_positive(r)
    r = {'verdicts': {'H_heap': {'verdict': 'POTENTIAL_LEAK'},
                      'H_meta': {'verdict': 'NO_INDICATION'}}}
    assert is_false_positive(r) == ['H_heap:POTENTIAL_LEAK']
    r = {'verdicts': {'H_heap': {'verdict': 'INSUFFICIENT_DATA'},
                      'H_meta': {'verdict': 'META_SUSPICION'}}}
    assert is_false_positive(r) == ['H_meta:META_SUSPICION']
    print('критерий FP (NO_INDICATION/INSUFFICIENT_DATA/alarm): OK')
    return 0 if not failures else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Верхняя граница FPR по Клопперу–Пирсону (предрегистрация '
                    'reports/fpr_experiment/PREREGISTRATION.md).')
    ap.add_argument('--results', nargs='+', default=[],
                    help='result.json, каталоги или glob-шаблоны')
    ap.add_argument('--alpha', type=float, default=0.05)
    ap.add_argument('--out-dir', default=None)
    ap.add_argument('--future-n', default='100,1000,10000',
                    help='N будущих запусков для теоремы (через запятую)')
    ap.add_argument('--delta', default='0.01,0.02,0.05',
                    help='delta для границы Хёффдинга (через запятую)')
    ap.add_argument('--selftest', action='store_true',
                    help='проверить расчёт на эталонных значениях')
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if not args.results:
        ap.error('укажите --results (или --selftest)')
    files = collect_results(args.results)
    if not files:
        print('result.json не найдены.', file=sys.stderr)
        return 2
    future_ns = [int(x) for x in str(args.future_n).split(',') if x.strip()]
    deltas = [float(x) for x in str(args.delta).split(',') if x.strip()]

    summary, rows = analyze(files, args.alpha, future_ns, deltas)
    print('Найдено result.json: %d' % len(files))
    print_report(summary)

    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        out = {
            'criterion': 'FP <=> H_heap in {POTENTIAL_LEAK, HIGH_SUSPICION} '
                         'OR H_meta == META_SUSPICION '
                         '(PREREGISTRATION.md §1.4, §20.5 run-level)',
            'summary': summary,
            'runs': rows,
        }
        with open(os.path.join(args.out_dir, 'fpr_summary.json'), 'w',
                  encoding='utf-8') as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        print('')
        print('Записано: %s' % os.path.join(args.out_dir, 'fpr_summary.json'))
    return 0


if __name__ == '__main__':
    sys.exit(main())