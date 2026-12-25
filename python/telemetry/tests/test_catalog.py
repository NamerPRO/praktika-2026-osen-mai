"""Проверка чтения и целостности реального каталога сценариев."""

from __future__ import annotations

from pathlib import Path

import pytest

from stand.catalog import (
    catalog_ids,
    filter_catalog,
    is_benign,
    is_leak,
    load_catalog,
    read_scenario,
)


def test_catalog_has_exactly_200_scenarios(catalog):
    assert len(catalog) == 200


def test_catalog_has_100_leak_and_100_benign(catalog):
    leak = [s for s in catalog if is_leak(s)]
    benign = [s for s in catalog if is_benign(s)]
    assert len(leak) == 100, f"leak-сценариев {len(leak)}"
    assert len(benign) == 100, f"benign-сценариев {len(benign)}"


def test_scenario_ids_are_unique(catalog):
    ids = [s.scenario_id for s in catalog]
    assert len(ids) == len(set(ids))


def test_every_entrypoint_source_exists(root: Path, catalog):
    missing = []
    for scenario in catalog:
        rel = scenario.entrypoint.replace(".", "/") + ".java"
        if not (root / "java" / "src" / rel).is_file():
            missing.append(f"{scenario.scenario_id}: {rel}")
    assert not missing, "нет исходников: " + ", ".join(missing[:10])


def test_every_scenario_yaml_parses(root: Path, catalog):
    for scenario in catalog:
        parsed = read_scenario(root, scenario.scenario_id)
        assert parsed.scenario_id == scenario.scenario_id
        assert parsed.entrypoint == scenario.entrypoint


@pytest.mark.parametrize(
    "scenario_class",
    [
        "heap_retention",
        "unbounded_growth",
        "thread_leak",
        "resource_leak",
        "offheap_accumulation",
        "native_fragmentation",
        "metaspace_growth",
        "input_driven",
        "resource_exhaustion",
    ],
)
def test_leak_taxonomy_classes_present(catalog, scenario_class):
    classes = {s.scenario_class for s in catalog}
    assert scenario_class in classes, f"нет категории {scenario_class}"


def test_benign_realistic_classes_present(catalog):
    classes = {s.scenario_class for s in catalog if is_benign(s)}
    expected = {
        "benign_stable",
        "benign_warmup",
        "benign_bounded_cache",
        "benign_load_change",
        "benign_periodic",
        "benign_spike_release",
        "benign_churn",
        "benign_pool_normal",
    }
    assert expected.issubset(classes), expected - classes


def test_combinations_exist(catalog):
    combos = [s for s in catalog if "," in (s.combination or "")]
    assert len(combos) >= 20, f"комбинированных сценариев всего {len(combos)}"


def test_load_and_parameters_are_populated(root: Path, catalog):
    for scenario in catalog:
        detailed = read_scenario(root, scenario.scenario_id)
        assert detailed.expected_behavior, scenario.scenario_id
        assert detailed.expected_growth_pattern, scenario.scenario_id
        assert detailed.expected_memory_domain, scenario.scenario_id
        assert detailed.base_rps is not None, scenario.scenario_id
        assert detailed.base_concurrency is not None, scenario.scenario_id


def test_filter_and_export_tsv(root: Path, catalog, tmp_path: Path):
    from stand.catalog import export_tsv

    benign = filter_catalog(catalog, scenario_type="benign")
    assert len(benign) == 100
    out = export_tsv(catalog, tmp_path / "apps.tsv")
    assert out.is_file()
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 201  # заголовок + 200


def test_catalog_ids_matches(root: Path, catalog):
    ids = catalog_ids(root)
    assert len(ids) == 200
    assert set(ids) == {s.scenario_id for s in catalog}


def test_load_catalog_is_deterministic(root: Path):
    first = [s.scenario_id for s in load_catalog(root)]
    second = [s.scenario_id for s in load_catalog(root)]
    assert first == second