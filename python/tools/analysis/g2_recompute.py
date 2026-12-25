#!/usr/bin/env python3
"""Независимый пересчёт основного индикатора G2 (f21 = S_g2) из сохранённого
bundle.json, БЕЗ запуска JVM. Зеркалит G2.compute (Final2.md §7) и Stats.

Назначение: доказать, что регресс BENIGN_025 в серии v6 вызван сменой
знаменателя n(w) (G2-Fix-1 исключает самоизмерение И из числителя, И из
знаменателя), а «узкий» фикс (исключать только из кандидатов, знаменатель
сохранять) возвращает 025 в тихое состояние.

Проверка достоверности: пересчёт с exclude=True обязан совпасть с S_g2,
записанным детектором в result.json.

Запуск:
  python tools/g2_recompute.py runs/verify_20261202_222457
"""
import json
import os
import sys
from math import ceil, floor


def median(a):
    if not a:
        return float('nan')
    c = sorted(a)
    n = len(c)
    if n % 2 == 1:
        return c[n // 2]
    return 0.5 * (c[n // 2 - 1] + c[n // 2])


def mad(a):
    if not a:
        return float('nan')
    med = median(a)
    return median([abs(x - med) for x in a])


def clip01(z):
    if z != z:
        return z
    return min(1.0, max(0.0, z))


def theil_sen(t, y):
    n = len(t)
    a = []
    for i in range(n):
        for j in range(i + 1, n):
            if t[j] > t[i]:
                a.append((y[j] - y[i]) / (t[j] - t[i]))
    return median(a) if a else float('nan')


def g2_f21(bundle, cfg, warm, t_end, mode):
    """Возвращает (s_g2, info dict).

    mode:
      'v5'  — инструмент в n(w) и в кандидатах (поведение до фикса);
      'v6'  — инструмент исключён из n(w) и из кандидатов (текущий G2-Fix-1);
      'fix' — инструмент ОСТАЁТСЯ в n(w), но исключается из кандидатов
              (предлагаемый узкий фикс: знаменатель как в v5, самоизмерение
              не может стать кандидатом).
    """
    in_nw = mode in ('v5', 'fix')
    in_cand = mode in ('v5',)
    delta_w = cfg['deltaW']
    q_floor = cfg['qFloor']
    m_w = cfg['mW']
    theta_n = cfg['thetaN']
    l21, u21 = cfg['L21'], cfg['U21']
    tw = warm['Tw']

    w_total = int(floor((t_end - tw) / delta_w))
    if w_total < 1:
        return float('nan'), {'reason': 'W_TOTAL<1'}
    n_w = [0] * w_total
    n_cw = {}
    self_excluded = 0
    for s in bundle['oldSamples']:
        t = s['t']
        if t < tw:
            continue
        cls = s['objectClass']
        is_instr = cls.startswith('lab.appkit.')
        if is_instr and not in_nw:
            # v6: полностью выброшен — ни знаменателя, ни кандидата
            self_excluded += 1
            continue
        wi = int(floor((t - tw) / delta_w))
        if wi < 0 or wi >= w_total:
            wi = min(w_total - 1, max(0, wi))
        n_w[wi] += 1
        if is_instr and not in_cand:
            # fix: знаменатель сохранён, но класс не становится кандидатом
            self_excluded += 1
            continue
        n_cw.setdefault(cls, [0] * w_total)[wi] += 1

    valid = [i for i in range(w_total) if n_w[i] > 0]
    wv = len(valid)
    if wv < 3:
        return float('nan'), {'reason': 'W_VALID<3', 'w_valid': wv}
    e_count = int(ceil(wv / 3.0))
    l_from = int(floor(2.0 * wv / 3.0))
    tau = [tw + valid[i] * delta_w + delta_w / 2.0 for i in range(wv)]
    med_tau_e = median(tau[0:e_count])
    med_tau_l = median(tau[l_from:wv])
    delta_tau_el = med_tau_l - med_tau_e
    n_valid = [n_w[valid[i]] for i in range(wv)]
    n_tilde = median(n_valid)
    n_floor = max(3.0, theta_n * n_tilde)

    allc = []
    for cls, arr in n_cw.items():
        share = [arr[valid[i]] / n_w[valid[i]] for i in range(wv)]
        cnt = [arr[valid[i]] for i in range(wv)]
        share_e = share[0:e_count]
        share_l = share[l_from:wv]
        cnt_l = cnt[l_from:wv]
        qc = median(share_l)
        n_late = median(cnt_l)
        sc = theil_sen(tau, share)
        denom = max(qc, q_floor)
        gc = float('nan') if sc != sc else clip01(sc * delta_tau_el / denom)
        ec = float('nan') if gc != gc else qc * min(1.0, gc)
        rc = sum(1 for i in range(wv) if arr[valid[i]] > 0)
        allc.append((cls, qc, n_late, sc, gc, ec, rc))

    cand = [c for c in allc
            if c[6] >= m_w and c[1] >= q_floor and c[2] >= n_floor
            and c[3] == c[3] and c[3] > 0 and c[5] == c[5]]
    e1 = max((c[5] for c in cand), default=0.0)
    s_g2 = clip01((e1 - l21) / (u21 - l21))
    top = sorted(cand, key=lambda c: -c[5])[:3]
    return s_g2, {
        'w_valid': wv, 'n_floor': n_floor, 'n_tilde': n_tilde,
        'self_excluded': self_excluded,
        'e1': e1,
        'top': [(c[0], round(c[1], 4), round(c[5], 4)) for c in top],
    }


def main(root):
    windows = sorted(d for d in os.listdir(root)
                     if os.path.isdir(os.path.join(root, d)))
    print('%-12s %-8s %-8s %-8s %-8s %-8s %s' % ('window', 'S_g2rec', 'v6', 'fix', 'v5', 'match', 'top(v6) | top(fix)'))
    flips = []
    for w in windows:
        rp = os.path.join(root, w, 'result.json')
        bp = os.path.join(root, w, 'bundle.json')
        if not (os.path.isfile(rp) and os.path.isfile(bp)):
            continue
        r = json.load(open(rp, encoding='utf-8'))
        b = json.load(open(bp, encoding='utf-8'))
        cfg = r['config']
        warm = r['warmup']
        t_end = r['journal']['t_interval'][1]
        rec = (r.get('channels') or {}).get('G2', {}).get('S_g2')
        s6, i6 = g2_f21(b, cfg, warm, t_end, 'v6')
        s5, i5 = g2_f21(b, cfg, warm, t_end, 'v5')
        sf, i_f = g2_f21(b, cfg, warm, t_end, 'fix')
        match = 'OK' if (rec == rec and s6 == s6 and abs(rec - s6) < 1e-9) else 'DIFF'
        print('%-12s %-8.4f %-8.4f %-8.4f %-8.4f %-8s %s | %s' % (
            w, rec if rec == rec else -1, s6 if s6 == s6 else -1,
            sf if sf == sf else -1, s5 if s5 == s5 else -1, match,
            i6.get('top'), i_f.get('top')))
        if s6 == s6 and sf == sf and abs(s6 - sf) > 1e-9:
            flips.append((w, rec, s6, sf, s5))
    print('\nокон с расхождением v6 vs fix: %d' % len(flips))
    for f in flips:
        print('  %-12s rec=%.4f v6=%.4f fix=%.4f v5=%.4f' % f)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'runs/verify_20261202_222457')
