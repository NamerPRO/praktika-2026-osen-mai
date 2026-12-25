#!/usr/bin/env python3
"""Задача 2 рецензии attempt-4: природа реальных остатков G1 (Full-only, дедуп).

Для каждого достаточно длинного реального ряда:
  - Theil-Sen линейный тренд -> остатки e1, phi_hat1(e1), MAD(e1);
  - квадратичный МНК-тренд  -> остатки e2, phi_hat1(e2), MAD(e2);
  - значимость кривизны (коэфф. при t^2, t-статистика МНК);
Вопрос: высокая phi_hat1 — подлинная персистентность (остаётся высокой после
квадратичного съёма) или артефакт нелинейности тренда (падает после e2)?
Источники: пилоты 006/014 (1440/3000 с) + окна корпуса v3 с n>=8 Full-точек.
"""
import json
import os

import numpy as np

ROOTS = {
    '006-пилот[0,1440]': ('runs/BENIGN_006_20261126_151855', 0, 1440),
    '006-плато[480,1440]': ('runs/BENIGN_006_20261126_151855', 480, 1440),
    '014-пилот[0,3000]': ('runs/BENIGN_014_20261126_151855', 0, 3000),
    '014-заполн[480,1440]': ('runs/BENIGN_014_20261126_151855', 480, 1440),
    '014-плато[2280,3000]': ('runs/BENIGN_014_20261126_151855', 2280, 3000),
}


def full_series(bundle_path, lo, hi):
    b = json.load(open(bundle_path, encoding='utf-8'))
    rec = b['recording']
    start = rec['startSec']
    f = sorted([g for g in (b.get('gc') or [])
                if 'Full' in str(g.get('name', '')) and g.get('when') == 'After GC'
                and start + lo <= g['t'] <= start + hi], key=lambda g: g['t'])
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
    return np.median((y[j] - y[i]) / (t[j] - t[i]))


def phi1(e):
    if np.allclose(e, 0):
        return 0.0
    return float(np.sum(e[:-1] * e[1:]) / np.sum(e * e))


def quad_fit(t, y):
    A = np.vstack([np.ones_like(t), t, t * t]).T
    c, *_ = np.linalg.lstsq(A, y, rcond=None)
    resid = y - A @ c
    dof = max(len(t) - 3, 1)
    s2 = float(resid @ resid) / dof
    cov = s2 * np.linalg.inv(A.T @ A + 1e-12 * np.eye(3))
    tstat = c[2] / np.sqrt(max(cov[2, 2], 1e-30))
    return c, resid, tstat


def analyze(tag, t, y):
    if len(t) < 6:
        print('%-22s n=%d  (меньше 6 — не анализируем)' % (tag, len(t)))
        return
    b = ts_slope(t, y)
    e1 = y - b * t
    c, e2, tstat = quad_fit(t, y)
    print('%-22s n=%2d | линейный:  phi1=%.3f MAD=%7.3f | квадратичный: phi1=%.3f MAD=%7.3f | кривизна t=%+6.2f' %
          (tag, len(t), phi1(e1), float(np.median(np.abs(e1 - np.median(e1)))),
           phi1(e2), float(np.median(np.abs(e2 - np.median(e2)))), tstat))


for tag, (root, lo, hi) in ROOTS.items():
    analyze(tag, *full_series(root + '/bundle.json', lo, hi))

print('\n=== Окна корпуса v3 с наибольшим числом Full-точек (n>=8) ===')
base = 'runs/verify_20261125_203228'
rows = []
for d in sorted(os.listdir(base)):
    try:
        t, y = full_series(os.path.join(base, d, 'bundle.json'), 0, 1e9)
    except Exception:
        continue
    if len(t) >= 8:
        rows.append((d, t, y))
rows.sort(key=lambda r: -len(r[1]))
print('окон с n>=8:', len(rows))
for d, t, y in rows[:12]:
    analyze('v3/' + d, t, y)
