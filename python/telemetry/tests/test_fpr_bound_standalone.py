"""Тесты расчёта верхней границы FPR (scripts/fpr_bound.py).

Проверяются: точная граница Клоппера–Пирсона на эталонных значениях,
вырождение в замкнутую форму при k=0 («правило трёх» из §20.8 Final2.md),
интервал Вильсона, предрегистрированный критерий ложного срабатывания
(PREREGISTRATION.md §1.4) и учёт не-benign прогонов.
"""

from __future__ import annotations

import importlib.util
import json
import math

import pytest


def _load_fpr_bound(root):
    """Импортировать scripts/fpr_bound.py как модуль (это скрипт, не пакет)."""
    path = root / "scripts" / "fpr_bound.py"
    spec = importlib.util.spec_from_file_location("fpr_bound", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def fpr(root):
    return _load_fpr_bound(root)


# ------------------------------------------------------------ эталонные числа

def test_cp_zero_errors_closed_form(fpr):
    """k=0: p_U обязано совпадать с 1-alpha^(1/n) (§20.8, правило трёх)."""
    for n in (8, 20, 59, 100):
        got = fpr.clopper_pearson_upper(0, n, 0.05)
        ref = fpr.closed_form_zero_errors(n, 0.05)
        assert got == pytest.approx(ref, rel=1e-12), n


def test_cp_known_value_100(fpr):
    """n=100, k=0, alpha=0.05 -> p_U = 1-0.05^(1/100) ~ 0.029513."""
    got = fpr.clopper_pearson_upper(0, 100, 0.05)
    assert got == pytest.approx(1.0 - 0.05 ** 0.01, rel=1e-12)
    assert 0.0295 < got < 0.0300


def test_cp_rule_of_three_is_upper_bound(fpr):
    """Ослабленная форма: p_U(k=0) <= 3/n + 1%."""
    for n in (20, 59, 100):
        assert fpr.clopper_pearson_upper(0, n, 0.05) <= 3.0 / n + 0.01


def test_cp_one_error_20(fpr):
    """n=20, k=1: эталон 0.2161061642 (scipy == mpmath, зафиксировано)."""
    got = fpr.clopper_pearson_upper(1, 20, 0.05)
    assert got == pytest.approx(0.2161061642, rel=1e-7)


def test_cp_all_errors_is_one(fpr):
    assert fpr.clopper_pearson_upper(20, 20, 0.05) == 1.0
    assert math.isnan(fpr.clopper_pearson_upper(0, 0, 0.05))


def test_mpmath_crosscheck_matches(fpr):
    """Независимый расчёт через mpmath.betainc должен совпадать со scipy."""
    mp = fpr.mpmath_crosscheck(1, 20, 0.05)
    if mp is None:  # mpmath может отсутствовать — тогда проверка неинформативна
        pytest.skip("mpmath не установлен")
    assert fpr.clopper_pearson_upper(1, 20, 0.05) == pytest.approx(mp, rel=1e-9)


def test_wilson_zero_of_20(fpr):
    lo, hi = fpr.wilson_interval(0, 20, 0.05)
    assert lo == pytest.approx(0.0, abs=1e-12)
    assert hi == pytest.approx(0.161125, rel=1e-5)


# ------------------------------------------------- критерий FP (предрегистрация)

def test_fp_criterion_quiet_runs_are_not_fp(fpr):
    quiet = {'verdicts': {'H_heap': {'verdict': 'NO_INDICATION'},
                          'H_meta': {'verdict': 'NO_INDICATION'}}}
    assert fpr.is_false_positive(quiet) == []
    insuff = {'verdicts': {'H_heap': {'verdict': 'INSUFFICIENT_DATA'},
                           'H_meta': {'verdict': 'INSUFFICIENT_DATA'}}}
    assert fpr.is_false_positive(insuff) == []


def test_fp_criterion_alarm_runs_are_fp(fpr):
    heap = {'verdicts': {'H_heap': {'verdict': 'POTENTIAL_LEAK'},
                         'H_meta': {'verdict': 'NO_INDICATION'}}}
    assert fpr.is_false_positive(heap) == ['H_heap:POTENTIAL_LEAK']
    high = {'verdicts': {'H_heap': {'verdict': 'HIGH_SUSPICION'},
                         'H_meta': {'verdict': 'NO_INDICATION'}}}
    assert fpr.is_false_positive(high) == ['H_heap:HIGH_SUSPICION']
    meta = {'verdicts': {'H_heap': {'verdict': 'INSUFFICIENT_DATA'},
                         'H_meta': {'verdict': 'META_SUSPICION'}}}
    assert fpr.is_false_positive(meta) == ['H_meta:META_SUSPICION']


# --------------------------------------------- учёт прогонов (сквозной тест)

def _write_result(path, scenario_id, stype, verdict_heap, verdict_meta='NO_INDICATION'):
    doc = {
        'scenarioId': scenario_id,
        'scenarioType': stype,
        'scenarioClass': 'benign_stable' if stype == 'benign' else 'heap_retention',
        'verdicts': {'H_heap': {'verdict': verdict_heap},
                     'H_meta': {'verdict': verdict_meta}},
        'dataQuality': {'globalStatus': 'OK'},
    }
    path.write_text(json.dumps(doc), encoding='utf-8')
    return path


def test_analyze_counts_and_excludes(fpr, tmp_path):
    """Два benign (один с тревогой) + один leak с тревогой: n=2, k=1,
    leak исключается из населения и не влияет на k."""
    files = [
        _write_result(tmp_path / 'b1.json', 'BENIGN_001', 'benign', 'NO_INDICATION'),
        _write_result(tmp_path / 'b2.json', 'BENIGN_002', 'benign', 'POTENTIAL_LEAK'),
        _write_result(tmp_path / 'l1.json', 'LEAK_001', 'leak', 'POTENTIAL_LEAK'),
    ]
    summary, rows = fpr.analyze([str(f) for f in files], 0.05, [1000], [0.05])
    assert summary['n_runs'] == 2
    assert summary['k_false_positives'] == 1
    assert summary['fp_scenarios'] == ['BENIGN_002']
    assert summary['excluded_non_benign'] == ['LEAK_001']
    assert summary['fpr_point'] == 0.5
    # k=1 из n=2: CP-граница обязана быть >= точечной оценки
    assert summary['cp_upper'] >= 0.5
    assert len(rows) == 3  # исключённый прогон виден в журнале, не выброшен


def test_hoeffding_numbers(fpr, tmp_path):
    f = _write_result(tmp_path / 'b.json', 'BENIGN_001', 'benign', 'NO_INDICATION')
    summary, _ = fpr.analyze([str(f)], 0.05, [1000], [0.05])
    (block,) = summary['future']
    assert block['N'] == 1000
    # граница Хёффдинга e^{-2*delta^2*N}: delta=0.05, N=1000 -> e^{-5}
    assert block['hoeffding']['0.0500'] == pytest.approx(math.exp(-5.0), rel=1e-12)
