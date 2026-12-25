#!/usr/bin/env python3
"""Агрегация качества данных серий v1 (attempt-1) и v3 для экспертного разбора.

Печатает секции:
  A. v3: оконные агрегаты (вердикты, статусы каналов, метрики полноты данных)
  B. v1 (attempt-1): те же агрегаты
  C. по-сценарное сравнение v1 -> v3
  D. deep-dive FP окон v3
  E. deep-dive INSUFFICIENT окон v3 (+ те же окна в v1)
"""
import json
import os
import glob
from collections import Counter

V1 = r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\готовые-части\2 - экспериментальный стенд этапа 1\реальные эксперименты\experimental-stand-attempt-1"
V3 = r"runs\verify_20261125_203228"

FP_V3 = {'BENIGN_006','BENIGN_007','BENIGN_010','BENIGN_012','BENIGN_013','BENIGN_014',
         'BENIGN_039','BENIGN_060','BENIGN_072','BENIGN_073','BENIGN_084','BENIGN_094',
         'BENIGN_096','BENIGN_098'}
INS_V3 = ['BENIGN_053','BENIGN_054','BENIGN_055','BENIGN_059','BENIGN_061','BENIGN_063','BENIGN_065']


def load(root):
    out = {}
    for d in sorted(glob.glob(os.path.join(root, 'BENIGN_*'))):
        sid = os.path.basename(d)
        try:
            res = json.load(open(os.path.join(d, 'result.json'), encoding='utf-8'))
            b = json.load(open(os.path.join(d, 'bundle.json'), encoding='utf-8'))
        except Exception as e:
            out[sid] = {'error': str(e)}
            continue
        osamp = b.get('oldSamples') or []
        known = sum(1 for s in osamp if (s.get('objectClass') or 'unknown') != 'unknown')
        with_age = sum(1 for s in osamp if s.get('objectAgeSec') is not None)
        gc = b.get('gc') or []
        full = sum(1 for g in gc if 'Full' in str(g.get('name', '')))
        g1 = (res.get('channels') or {}).get('G1') or {}
        g2 = (res.get('channels') or {}).get('G2') or {}
        g3 = (res.get('channels') or {}).get('G3') or {}
        h = ((res.get('verdicts') or {}).get('H_heap') or {})
        out[sid] = {
            'verdict': h.get('verdict'),
            'score': h.get('score'),
            'path': h.get('path'),
            'labels': h.get('labels') or [],
            'g1_status': g1.get('status'),
            'g2_status': g2.get('status'),
            'g3_status': g3.get('status'),
            'g3_k': g3.get('k') if g3.get('k') is not None else g3.get('K'),
            'g2_wvalid': g2.get('W_valid'),
            'f24': g2.get('f24_retention_repeatability'),
            'risk': res.get('risk') or {},
            'warmup': res.get('warmup') or {},
            'dataQuality': res.get('dataQuality'),
            'oldSamples': len(osamp),
            'old_known_pct': 100.0 * known / len(osamp) if osamp else float('nan'),
            'old_with_age_pct': 100.0 * with_age / len(osamp) if osamp else float('nan'),
            'gc': len(gc), 'gc_full': full,
            'oc_slices': len(b.get('objectCount') or []),
            'samples': len(b.get('heap') or []),
            'retention': len(b.get('retention') or []) if 'retention' in b else None,
            'has_retention_key': 'retention' in b,
            'collectionErrors': b.get('collectionErrors') or [],
            'collectionWarnings': b.get('collectionWarnings') or [],
            'recording': b.get('recording') or {},
            'sampling': b.get('sampling') or {},
        }
    return out


def agg(rows, tag):
    print(f"===== {tag} =====")
    v = Counter(r['verdict'] for r in rows.values() if 'verdict' in r)
    print('verdicts:', dict(v))
    st = Counter(r['g1_status'] for r in rows.values())
    print('G1 status:', dict(st))
    st2 = Counter(r['g2_status'] for r in rows.values())
    print('G2 status:', dict(st2))
    st3 = Counter(r['g3_status'] for r in rows.values())
    print('G3 status:', dict(st3))
    ok = [r['old_known_pct'] for r in rows.values() if r.get('oldSamples')]
    age = [r['old_with_age_pct'] for r in rows.values() if r.get('oldSamples')]
    print('oldSamples: n in [%d..%d], known-class %%: min=%.1f med=%.1f, withAge %%: med=%.1f' % (
        min(r['oldSamples'] for r in rows.values() if r.get('oldSamples') is not None),
        max(r['oldSamples'] for r in rows.values() if r.get('oldSamples') is not None),
        min(ok), sorted(ok)[len(ok)//2], sorted(age)[len(age)//2]))
    print('gc events: min=%d med=%d max=%d; gc Full: med=%d' % (
        min(r['gc'] for r in rows.values()), sorted(r['gc'] for r in rows.values())[len(rows)//2],
        max(r['gc'] for r in rows.values()),
        sorted(r['gc_full'] for r in rows.values())[len(rows)//2]))
    print('objectCount slices: min=%d med=%d max=%d' % (
        min(r['oc_slices'] for r in rows.values()),
        sorted(r['oc_slices'] for r in rows.values())[len(rows)//2],
        max(r['oc_slices'] for r in rows.values())))
    print('heap samples: min=%d med=%d max=%d' % (
        min(r['samples'] for r in rows.values()),
        sorted(r['samples'] for r in rows.values())[len(rows)//2],
        max(r['samples'] for r in rows.values())))
    ret = [r['retention'] for r in rows.values() if r.get('has_retention_key')]
    if ret:
        print('retention chains: windows with >=1 chain: %d/100; median=%d max=%d' % (
            sum(1 for x in ret if x), sorted(ret)[len(ret)//2], max(ret)))
    else:
        print('retention: KEY ABSENT (серия без снимка удержаний)')
    lab = Counter(l for r in rows.values() for l in (r.get('labels') or []) if not l.startswith('SHARE_ONLY'))
    print('labels (без SHARE_ONLY_*):')
    for k, n in lab.most_common(12):
        print('   %-42s %d' % (k, n))
    errs = sum(len(r['collectionErrors']) for r in rows.values())
    warns = Counter(w for r in rows.values() for w in r['collectionWarnings'])
    print('collectionErrors total:', errs, '| warnings:', dict(warns))
    rec = [r['recording'].get('durationSec') for r in rows.values() if r.get('recording')]
    jvm = [r['recording'].get('startSec', 0) - r['recording'].get('jvmStartSec', 0)
           for r in rows.values() if r.get('recording')]
    print('recording duration med=%.1f; warmup (start-jvmStart) med=%.1f' % (
        sorted(rec)[len(rec)//2], sorted(jvm)[len(jvm)//2]))
    g2v = Counter(r['g2_wvalid'] for r in rows.values())
    print('G2 W_valid distribution:', dict(sorted(g2v.items(), key=lambda x: (x[0] is None, x[0]))))
    print()


r3 = load(V3)
r1 = load(V1)
agg(r3, 'A. СЕРИЯ v3 (runs\\verify_20261125_203228)')
agg(r1, 'B. СЕРИЯ v1 (attempt-1)')

print('===== C. по-сценарное сравнение v1 -> v3 =====')
same = flip_up = flip_down = ins3 = 0
changed = []
for sid in sorted(r3):
    a, b = r1.get(sid, {}), r3[sid]
    va, vb = a.get('verdict'), b.get('verdict')
    alarm = {'POTENTIAL_LEAK', 'HIGH_SUSPICION'}
    if va == vb:
        same += 1
    elif va in alarm and vb not in alarm:
        flip_down += 1; changed.append(f'{sid}: {va}->{vb}')
    elif vb in alarm and va not in alarm:
        flip_up += 1; changed.append(f'{sid}: {va}->{vb}')
    elif vb == 'INSUFFICIENT_DATA':
        ins3 += 1; changed.append(f'{sid}: {va}->INSUFFICIENT_DATA')
    else:
        changed.append(f'{sid}: {va}->{vb}')
print('одинаковые вердикты:', same, '| v1 FP -> чисто:', flip_down, '| чисто -> FP:', flip_up,
      '| -> INSUFFICIENT:', ins3)
for c in changed:
    print('   ', c)
print()

print('===== D. FP-окна v3 (deep-dive) =====')
hdr = '%-12s %-22s %-8s %-7s %-4s %-6s %-6s %s'
print(hdr % ('scenario', 'verdict/S_g1', 'G1', 'G2', 'K_g3', 'f24', 'T_OOM', 'labels(sel)'))
for sid in sorted(FP_V3):
    r = r3[sid]
    toom = (r['risk'] or {}).get('tOomSec') or (r['risk'] or {}).get('t_oom') or (r['risk'] or {}).get('T_OOM')
    labs = [l for l in r['labels'] if l in ('LATE_FLAT', 'HEADROOM_CAPACITY_ANCHOR',
                                            'ABS_TREND_UNRELIABLE', 'NO_SERIES_WITH_3_POINTS',
                                            'FORECAST_UNRELIABLE', 'URGENT', 'SLOW_GROWTH')]
    f24 = r['f24']
    print(hdr % (sid, f"{r['verdict']}/{r['score']:.3f}" if isinstance(r['score'], (int, float)) else r['verdict'],
                str(r['g1_status'])[:7], str(r['g2_status'])[:6], str(r['g3_k']),
                ('%.2f' % f24) if isinstance(f24, (int, float)) else '—',
                str(toom)[:6] if toom else '—', ','.join(labs[:4])))
print()

print('===== E. INSUFFICIENT-окна v3 (+ те же окна в v1) =====')
print('%-12s %-11s %-10s %-8s %-6s | %-11s %-10s %-8s %-6s' % (
    'scenario', 'v3 verdict', 'v3 gc', 'v3 Full', 'v3 ocK', 'v1 verdict', 'v1 gc', 'v1 Full', 'v1 ocK'))
for sid in INS_V3:
    a, b = r1.get(sid, {}), r3[sid]
    print('%-12s %-11s %-10d %-8d %-6d | %-11s %-10d %-8d %-6d' % (
        sid, str(b['verdict'])[:11], b['gc'], b['gc_full'], b['oc_slices'],
        str(a.get('verdict'))[:11], a.get('gc', -1), a.get('gc_full', -1), a.get('oc_slices', -1)))
print()
print('=== G1 labels в INSUFFICIENT-окнах v3 ===')
for sid in INS_V3:
    print('  ', sid, r3[sid]['labels'][:6])
print()
print('=== dataQuality (result.json) выборочно: v3 BENIGN_001 ===')
print(json.dumps(r3['BENIGN_001']['dataQuality'], ensure_ascii=False)[:400])
print('=== warmup (v3 BENIGN_001) ===')
print(json.dumps(r3['BENIGN_001']['warmup'], ensure_ascii=False)[:300])
print('=== risk FP-окна: поля ===')
for sid in sorted(FP_V3):
    rk = r3[sid]['risk']
    keys = [k for k in rk.keys()][:8]
    print('  ', sid, {k: rk[k] for k in keys if not isinstance(rk[k], (list, dict))})
