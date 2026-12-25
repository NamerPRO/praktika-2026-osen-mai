#!/usr/bin/env python3
"""Оценка узкого G2-фикса БЕЗ нового прогона, на тех же JFR-данных.

Идея: детектор детерминирован по bundle.json. Значит, изменив только
детерминированную часть G2 (знаменатель n(w) и состав кандидатов), можно
пересчитать итоговый вердикт по уже собранной телеметрии — без запуска JVM
и без run-to-run разброса.

Три варианта G2:
  v5  — инструмент (lab.appkit.*) в n(w) и в кандидатах (до фикса);
  v6  — инструмент исключён из n(w) и из кандидатов (текущий G2-Fix-1) → регресс 025;
  fix — инструмент ОСТАЁТСЯ в n(w), исключается только из кандидатов (узкий фикс).

Самопроверка: пересчёт v6 (S_g2 и вердикт) обязан совпасть с записанным
result.json. Совпало → движок вердикта верен → вердикты fix достоверны.

Запуск:
  python tools/v6_corrected_eval.py <partA> <tail>
"""
import json
import os
import sys
from math import comb, ceil, floor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g2_recompute import g2_f21, median  # noqa: E402

V5 = 'runs/verify_20261202_141441'
T_TRIG = 0.7
T_G = 0.5


# --- Decision.java: verdictFromScore + applyCaps -----------------------------
def _rank(v):
    return {'NO_INDICATION': 0, 'POTENTIAL_LEAK': 1, 'HIGH_SUSPICION': 2}.get(v, -1)


def verdict_from_score(s, k, caps):
    if s != s:
        return 'INSUFFICIENT_DATA'
    if s < T_TRIG:
        v = 'NO_INDICATION'
    elif k == 2:
        v = 'HIGH_SUSPICION'
    else:
        v = 'POTENTIAL_LEAK'
    # applyCaps (порядок как в Java)
    if caps['warmCapped'] and _rank(v) > _rank('POTENTIAL_LEAK'):
        v = 'POTENTIAL_LEAK'
    if caps['shortObs'] and _rank(v) > _rank('POTENTIAL_LEAK'):
        v = 'POTENTIAL_LEAK'
    if caps['g2Only'] and _rank(v) > _rank('POTENTIAL_LEAK'):
        v = 'POTENTIAL_LEAK'
    if caps['youngSeries'] and caps['seriesPriority'] == 3 \
            and v == 'HIGH_SUSPICION' and k < 2:
        v = 'POTENTIAL_LEAK'
    return v


def offline_verdict(res, s_g2):
    g1 = res['channels']['G1']
    g2 = res['channels']['G2']
    cal = res['calibration']
    warm = res['warmup']
    sp = g1.get('seriesPriority') or 0
    caps = {'warmCapped': bool(warm.get('capped')), 'shortObs': bool(g1.get('shortObs')),
            'g2Only': False, 'youngSeries': sp == 3, 'seriesPriority': sp}
    g1_in = g1.get('status') in ('VALID', 'DEGRADED') and not cal.get('g1Excluded')
    g2_in = g2.get('status') in ('VALID', 'DEGRADED')
    sg1 = g1.get('S_g1')
    x = None if sg1 is None or sg1 != sg1 else max(sg1, 0.0)
    y = None if (not g2_in or s_g2 is None or s_g2 != s_g2) else max(s_g2, 0.0)
    if g1_in and x is not None:
        s = max(x, y) if y is not None else x
        k = (1 if x >= T_G else 0) + (1 if (y is not None and y >= T_G) else 0)
        return verdict_from_score(s, k, caps), 'G1_PRIMARY', k, s
    if g2_in and y is not None and y >= T_TRIG:
        caps['g2Only'] = True
        return 'POTENTIAL_LEAK', 'G2_ONLY', 0, y
    return 'INSUFFICIENT_DATA', 'NO_CHANNEL', 0, x


def cp_upper(k, n, alpha=0.05):
    from scipy.stats import beta
    if n == 0:
        return float('nan')
    if k == 0:
        return 1 - alpha ** (1.0 / n)
    return float(beta.ppf(1 - alpha, k + 1, n - k))


def exact_mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    lo = min(b, c)
    return min(1.0, 2.0 * sum(comb(n, i) for i in range(0, lo + 1)) / 2 ** n)


def alarm(v):
    return v in ('POTENTIAL_LEAK', 'HIGH_SUSPICION')


def load_window(root, w):
    rp = os.path.join(root, w, 'result.json')
    bp = os.path.join(root, w, 'bundle.json')
    if not (os.path.isfile(rp) and os.path.isfile(bp)):
        return None
    r = json.load(open(rp, encoding='utf-8'))
    b = json.load(open(bp, encoding='utf-8'))
    t_end = r['journal']['t_interval'][1]
    return r, b, r['config'], r['warmup'], t_end


def main(part_a, tail):
    windows = {}
    for root in [part_a, tail]:
        if not os.path.isdir(root):
            continue
        for w in sorted(os.listdir(root)):
            if os.path.isdir(os.path.join(root, w)):
                windows[w] = root
    v5root = V5
    v5 = {}
    if os.path.isdir(v5root):
        for w in os.listdir(v5root):
            if os.path.isfile(os.path.join(v5root, w, 'result.json')):
                v5[w] = json.load(open(os.path.join(v5root, w, 'result.json'),
                                       encoding='utf-8'))

    rows = {}
    mismatch = 0
    for w, root in sorted(windows.items()):
        got = load_window(root, w)
        if got is None:
            continue
        r, b, cfg, warm, t_end = got
        s_v6 = (r['channels']['G2'].get('S_g2'))
        rec_verdict = (r['verdicts']['H_heap'].get('verdict'))
        # самопроверка движка вердикта
        v_v6, path, k, score = offline_verdict(r, s_v6)
        if v_v6 != rec_verdict:
            mismatch += 1
            print('!!! вердикт-движок расходится на %s: rec=%s offline=%s' % (w, rec_verdict, v_v6))
        s_v5, _ = g2_f21(b, cfg, warm, t_end, 'v5')
        s_fx, _ = g2_f21(b, cfg, warm, t_end, 'fix')
        rows[w] = {
            'root': root,
            'rec': rec_verdict,
            'v6': offline_verdict(r, s_v6)[0],
            'fix': offline_verdict(r, s_fx)[0],
            'sg2_v6': s_v6, 'sg2_fix': s_fx,
            'sg1': r['channels']['G1'].get('S_g1'),
        }
    print('самопроверка v6-вердикта: окон=%d, расхождений=%d' % (len(rows), mismatch))

    def fp_set(field, universe):
        return sorted(w for w in universe if w in rows and alarm(rows[w][field]))
    a_windows = [w for w, rt in sorted(windows.items()) if rt == part_a]
    all_windows = sorted(rows)

    print('\n=== FPR на доступных окнах (по частям) ===')
    for label, universe in [('v6-частьA', a_windows), ('v6-все', all_windows)]:
        n = len(universe)
        if n == 0:
            continue
        for fld in ('rec', 'v6', 'fix'):
            fp = fp_set(fld, universe)
            print('  %-9s %-4s n=%d k=%d FPR=%.3f p_U(95%%)=%.4f  FP=%s'
                  % (label, fld, n, len(fp), len(fp) / n, cp_upper(len(fp), n), fp))

    print('\n=== G1-часть (независимость от G2-фикса) ===')
    for w in a_windows:
        if w not in rows:
            continue
        sg1 = rows[w]['sg1']
        # G1-вклад: тревога G1, если max(S_g1,0) >= 0.7
        g1_alarm = sg1 is not None and sg1 >= T_TRIG
        # вердикт 007/039 приходит от G1 (S_g2 пусто/тихо)
        if g1_alarm:
            print('  G1-тревога: %s S_g1=%.4f verdict=%s' % (w, sg1, rows[w]['rec']))

    print('\n=== McNemar (парно по окнам, доступным и в v5) ===')
    for fld in ('v6', 'fix'):
        common = [w for w in all_windows if w in v5]
        b = [w for w in common if alarm(rows[w][fld]) and not alarm(_v(v5[w]))]
        c = [w for w in common if alarm(_v(v5[w])) and not alarm(rows[w][fld])]
        print('  %s↔v5: n_общих=%d  только %s: %s  только v5: %s  p=%.4f'
              % (fld, len(common), fld, b, c, exact_mcnemar(len(b), len(c))))
        for w in c:
            print('        − потерян: %s (v5=%s → %s=%s)' % (w, _v(v5[w]), fld, rows[w][fld]))


def _v(res):
    return (res.get('verdicts') or {}).get('H_heap', {}).get('verdict')


if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else 'runs/verify_20261202_222457'
    t = sys.argv[2] if len(sys.argv) > 2 else 'runs/verify_20261203_004932'
    main(a, t)
