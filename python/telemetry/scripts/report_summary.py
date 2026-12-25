#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сводка результатов детектора стенда.

Читает один или несколько ``result.json`` (и лежащий рядом ``info.json``) и
печатает таблицу; при ``--out-dir`` дополнительно пишет ``summary.json`` и
``summary.csv``.

Почему Python, а не PowerShell: в ``result.json`` журнал содержит ключи ``M`` и
``m`` (верхний/нижний регистр), из-за чего ``ConvertFrom-Json`` в Windows
PowerShell падает с ошибкой о дубликате ключа.

Примеры:
    python scripts/report_summary.py --results runs/leak001/result.json
    python scripts/report_summary.py --results runs/a/result.json runs/b/result.json --out-dir reports/verify_1
    python scripts/report_summary.py --results runs/verify_1/ --out-dir reports/verify_1
"""

import argparse
import csv
import glob
import json
import os
import sys


def load_json(path):
    with open(path, 'r', encoding='utf-8') as fh:
        return json.load(fh)


def collect_results(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files.extend(sorted(glob.glob(os.path.join(p, '**', 'result.json'), recursive=True)))
        elif os.path.isfile(p):
            files.append(p)
        else:
            # glob-шаблон
            files.extend(sorted(glob.glob(p, recursive=True)))
    # уникализируем, сохраняя порядок
    seen = set()
    out = []
    for f in files:
        a = os.path.abspath(f)
        if a not in seen:
            seen.add(a)
            out.append(a)
    return out


def expected_label(scenario_type):
    if scenario_type in ('leak', 'resource_exhaustion'):
        return 'leak'
    if scenario_type == 'benign':
        return 'benign'
    return scenario_type or '?'


def extract(result_path):
    r = load_json(result_path)
    journal = r.get('journal') or {}
    verdicts = r.get('verdicts') or {}
    hh = verdicts.get('H_heap') or {}
    dq = r.get('dataQuality') or {}

    info = {}
    info_path = os.path.join(os.path.dirname(result_path), 'info.json')
    if os.path.isfile(info_path):
        try:
            info = load_json(info_path)
        except Exception:
            info = {}

    container_avail = info.get('container_telemetry_available')
    if container_avail is None:
        container_avail = '?'

    return {
        'scenario': r.get('scenarioId') or r.get('appId') or '?',
        'scenario_class': r.get('scenarioClass') or '?',
        'scenario_type': r.get('scenarioType') or '?',
        'expected': expected_label(r.get('scenarioType')),
        'verdict': hh.get('verdict', '?'),
        'S_g1': journal.get('S_g1'),
        'S_g2': journal.get('S_g2'),
        'k': journal.get('k'),
        'globalStatus': dq.get('globalStatus', '?'),
        'container_telemetry': container_avail,
        'result_path': os.path.abspath(result_path),
    }


FLAGGED = ('POTENTIAL_LEAK', 'HIGH_SUSPICION')
# Вердикты, которые не считаются «тихим» отрицанием и требуют ручного разбора.
INCONCLUSIVE = ('INSUFFICIENT_DATA', '?', '')
# Домены, где канал H_heap по определению не является основным свидетельством.
NON_HEAP_CLASSES = (
    'thread_leak', 'resource_leak', 'resource_exhaustion', 'offheap_accumulation',
    'native_fragmentation', 'metaspace_growth',
)


def analyze(rows):
    """Простая сводка: сколько утечек/доброкачественных помечено.

    ВАЖНО: это не замена метрикам §20 (ROC, ДИ) — только первичная сводка по
    репрезентативному набору с зафиксированной конфигурацией (-Xmx, длительность).
    """
    leak_rows = [r for r in rows if r['expected'] == 'leak']
    benign_rows = [r for r in rows if r['expected'] == 'benign']
    res_exh = [r for r in rows if r['expected'] == 'resource_exhaustion']

    def flagged(rs):
        return [r for r in rs if r['verdict'] in FLAGGED]

    tp = flagged(leak_rows)
    fp = flagged(benign_rows)
    inconclusive = [r for r in rows if r['verdict'] in INCONCLUSIVE]
    heap_domain = [r for r in leak_rows if r['scenario_class'] not in NON_HEAP_CLASSES]

    return {
        'total': len(rows),
        'leaks': len(leak_rows),
        'benign': len(benign_rows),
        'resource_exhaustion': len(res_exh),
        'flagged_leaks': len(tp),
        'flagged_benign': len(fp),
        'tp': len(tp),
        'fp': len(fp),
        'tpr': (len(tp) / len(leak_rows)) if leak_rows else None,
        'fpr': (len(fp) / len(benign_rows)) if benign_rows else None,
        'inconclusive': len(inconclusive),
        'inconclusive_ids': [r['scenario'] for r in inconclusive],
        'leaks_heap_domain': len(heap_domain),
        'flagged_leaks_heap_domain': len(flagged(heap_domain)),
        'note': ('t_trigger=0.7 => порог роста H_heap ~0.175*Xmx за окно; '
                 'не-кучные классы (потоки/ресурсы/off-heap/native/metaspace) '
                 'H_heap-каналом по определению не ловятся (§7-§10)'),
    }


def fmt_num(v):
    if v is None:
        return '-'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, float):
        return ('%.4f' % v).rstrip('0').rstrip('.')
    return str(v)


ROWS = [
    ('scenario', 'scenario'),
    ('scenario_class', 'class'),
    ('expected', 'expected'),
    ('verdict', 'verdict'),
    ('S_g1', 'S_g1'),
    ('S_g2', 'S_g2'),
    ('k', 'k'),
    ('globalStatus', 'globalStatus'),
    ('container_telemetry', 'container-telemetry'),
]


def print_table(rows):
    if not rows:
        print('Нет результатов.')
        return
    widths = {}
    for key, title in ROWS:
        widths[key] = max(len(title), max(len(fmt_num(r.get(key))) for r in rows))
    header = ' | '.join(title.ljust(widths[key]) for key, title in ROWS)
    sep = '-+-'.join('-' * widths[key] for key, _ in ROWS)
    print(header)
    print(sep)
    for r in rows:
        print(' | '.join(fmt_num(r.get(key)).ljust(widths[key]) for key, _ in ROWS))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Сводка result.json стенда.')
    ap.add_argument('--results', nargs='+', required=True,
                    help='файлы result.json, каталоги или glob-шаблоны')
    ap.add_argument('--out-dir', default=None,
                    help='куда записать summary.json и summary.csv (необязательно)')
    args = ap.parse_args(argv)

    files = collect_results(args.results)
    rows = [extract(f) for f in files]

    print('Найдено result.json: %d' % len(rows))
    print_table(rows)

    stats = analyze(rows)
    print('')
    print('Сводка (репрезентативный набор, H_heap): '
          'утечек помечено %d/%d (TPR=%.3f), доброкачественных %d/%d (FPR=%.3f), '
          'неоднозначных %d'
          % (stats['flagged_leaks'], stats['leaks'], stats['tpr'] or 0.0,
             stats['flagged_benign'], stats['benign'], stats['fpr'] or 0.0,
             stats['inconclusive']))

    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        summary = {
            'count': len(rows),
            'stats': stats,
            'results': rows,
        }
        json_path = os.path.join(args.out_dir, 'summary.json')
        with open(json_path, 'w', encoding='utf-8') as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)

        csv_path = os.path.join(args.out_dir, 'summary.csv')
        fieldnames = [k for k, _ in ROWS] + ['result_path']
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=fieldnames)
            w.writeheader()
            for r in rows:
                w.writerow({k: fmt_num(r.get(k)) if k != 'result_path' else r.get(k)
                            for k in fieldnames})
        print('\nЗаписано:')
        print('  ' + json_path)
        print('  ' + csv_path)

    return 0


if __name__ == '__main__':
    sys.exit(main())
