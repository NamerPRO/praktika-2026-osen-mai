"""Build the combined 444-example dataset: real 160 + LEAK_TESTS 84 + synthetic 200.

Sources (all existing, read-only):
  * data/datasets/m1/             - 160 real windows (130 benign / 30 leak)
  * data/leak_tests/              - 84 LEAK_TESTS leak scenarios (prepared by leak_tests_prepare_dataset.py)
  * data/synthetic/               - 200 synthetic scenarios (100 leak / 100 benign)

Outputs are placed under data/datasets/m1_444/:
  dataset_444_{A2_b,B2_bd,C2_bdmask,D_b_d_hs_he_mask}.csv/.parquet
  dataset_444_service_fields.csv
  dataset_444_analytic_features.csv/.parquet
  dataset_444_checks.json, DATA_FORMAT_M1_444.md

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/m1_combined_444_dataset.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import DATASETS_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402

K = 8
OUT = ensure_dir(DATASETS_DIR / "m1_444")
TABLES = ensure_dir(TABLES_DIR / "m1_444")

SERVICE_COLS = [
    "sample_id", "scenario_id", "run_id", "family", "label", "K",
    "original_segment_count", "merge_count", "data_quality", "group_key",
    "scenario_class", "source_group", "label_name", "n_points",
    "window_duration_s", "file_stem", "segment_types", "sum_duration_norm",
    "description", "memory_domain", "expected_growth_pattern", "leak_types", "mechanism",
]
SUFFIX = {"A2": "A2_b", "B2": "B2_bd", "C2": "C2_bdmask", "D": "D_b_d_hs_he_mask"}


def norm_service(df: pd.DataFrame, source_group: str) -> pd.DataFrame:
    df = df.copy()
    df["source_group"] = source_group
    for c in SERVICE_COLS:
        if c not in df.columns:
            df[c] = ""
    for c in ["original_segment_count", "merge_count", "n_points", "label", "K"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    for c in ["window_duration_s", "sum_duration_norm"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ["sample_id", "scenario_id", "run_id", "family", "data_quality", "group_key",
              "scenario_class", "source_group", "label_name", "file_stem", "segment_types",
              "description", "memory_domain", "expected_growth_pattern", "leak_types", "mechanism"]:
        df[c] = df[c].fillna("").astype(str)
    return df[SERVICE_COLS]


def main() -> None:
    parts_manifests = []

    # real 160
    real_svc = pd.read_csv(DATASETS_DIR / "m1" / "dataset_m1_service_fields.csv")
    real_svc = norm_service(real_svc, "real_160")
    real_svc["source_group"] = real_svc["source_group"].replace({"real_160": "real_160"})
    parts_manifests.append(("real", real_svc, DATASETS_DIR / "m1", "dataset_m1"))

    # leak_tests 84
    lt_svc = pd.read_csv(ROOT / "data" / "leak_tests" / "leak_tests_dataset_service_fields.csv")
    lt_svc = norm_service(lt_svc, "leak_tests")
    parts_manifests.append(("leak_tests", lt_svc, ROOT / "data" / "leak_tests", "leak_tests_dataset"))

    # synthetic 200
    syn_svc = pd.read_csv(ROOT / "data" / "synthetic" / "synthetic_m1_dataset_service_fields.csv")
    syn_svc = norm_service(syn_svc, "synthetic")
    parts_manifests.append(("synthetic", syn_svc, ROOT / "data" / "synthetic", "synthetic_m1_dataset"))

    service = pd.concat([p[1] for p in parts_manifests], ignore_index=True)
    assert len(service) == 444, len(service)
    assert service["sample_id"].is_unique
    assert service["label"].value_counts().to_dict() == {0: 230, 1: 214}, service["label"].value_counts().to_dict()
    assert service["sample_id"].notna().all()
    service.to_csv(OUT / "dataset_444_service_fields.csv", index=False)

    # Feature variants: concat features from each source in the same row order
    variant_info = {}
    frames = {}
    for v in ["A2", "B2", "C2", "D"]:
        fcols = feature_column_names_v2(K, v)
        blocks = []
        for source_name, svc, base_dir, prefix in parts_manifests:
            fp = base_dir / f"{prefix}_{SUFFIX[v]}.csv"
            df = pd.read_csv(fp)
            assert df["sample_id"].tolist() == svc["sample_id"].tolist(), (v, source_name)
            assert set(fcols).issubset(df.columns), (v, source_name, set(fcols) - set(df.columns))
            blocks.append(df[fcols])
        feat_df = pd.concat(blocks, ignore_index=True)
        assert len(feat_df) == 444 and not feat_df.isna().any().any()
        df_out = pd.concat([service.reset_index(drop=True), feat_df.reset_index(drop=True)], axis=1)
        fname = f"dataset_444_{SUFFIX[v]}"
        df_out.to_csv(OUT / f"{fname}.csv", index=False)
        df_out.to_parquet(OUT / f"{fname}.parquet", index=False)
        frames[v] = df_out
        variant_info[v] = {"file_base": fname, "n_rows": len(df_out), "n_features": len(fcols), "feature_columns": fcols}

    # Analytic features (G1/G2/G3/Q/F) from real, leak_tests, synthetic
    an_parts = []
    an_sources = [
        ("real", PROCESSED_DIR / "analytic" / "analytic_features_real.csv"),
        ("leak_tests", ROOT / "data" / "leak_tests" / "leak_tests_analytic_features.csv"),
        ("synthetic", ROOT / "data" / "synthetic" / "synthetic_analytic_features.csv"),
    ]
    svc_by_id = service.set_index("sample_id")
    for name, path in an_sources:
        a = pd.read_csv(path)
        a["source_group"] = name
        for meta_col in ["label", "label_name", "family", "scenario_class"]:
            if meta_col not in a.columns:
                a[meta_col] = a["sample_id"].map(svc_by_id[meta_col])
            else:
                # fill any missing values from combined service metadata
                miss = a[meta_col].isna()
                if miss.any():
                    a.loc[miss, meta_col] = a.loc[miss, "sample_id"].map(svc_by_id[meta_col])
        for c in ANALYTIC_FEATURE_COLUMNS:
            if c not in a.columns:
                a[c] = 0.0
        a = a.copy()
        an_parts.append(a[["sample_id", "label", "label_name", "family", "scenario_class", "source_group"] + ANALYTIC_FEATURE_COLUMNS])
    an_all = pd.concat(an_parts, ignore_index=True)
    an_all = an_all.set_index("sample_id").reindex(service["sample_id"]).reset_index()
    assert an_all["sample_id"].tolist() == service["sample_id"].tolist()
    assert not an_all[ANALYTIC_FEATURE_COLUMNS].isna().any().any()
    an_all.to_csv(OUT / "dataset_444_analytic_features.csv", index=False)
    an_all.to_parquet(OUT / "dataset_444_analytic_features.parquet", index=False)

    # checks
    checks = {
        "n_total": int(len(service)),
        "n_benign": int((service["label"] == 0).sum()),
        "n_leak": int((service["label"] == 1).sum()),
        "by_source": service.groupby("source_group")["label"].agg(n="size", n_leak="sum").assign(n_benign=lambda d: d["n"] - d["n_leak"]).reset_index().to_dict(orient="records"),
        "n_groups": int(service["group_key"].nunique()),
        "groups_by_source": service.groupby("source_group")["group_key"].nunique().to_dict(),
        "data_quality": service["data_quality"].value_counts().to_dict(),
        "n_points_total": int(service["n_points"].sum()),
        "n_points_min": int(service["n_points"].min()),
        "n_points_max": int(service["n_points"].max()),
        "analytic_features_n": len(ANALYTIC_FEATURE_COLUMNS),
        "variants": variant_info,
        "analytic_no_nan": bool(not an_all[ANALYTIC_FEATURE_COLUMNS].isna().any().any()),
        "G1_status_missing_by_source": an_all.groupby("source_group")["g1_status_missing"].sum().to_dict() if "g1_status_missing" in an_all.columns else {},
        "G2_status_missing_by_source": an_all.groupby("source_group")["g2_status_missing"].sum().to_dict() if "g2_status_missing" in an_all.columns else {},
        "G3_status_missing_by_source": an_all.groupby("source_group")["g3_status_missing"].sum().to_dict() if "g3_status_missing" in an_all.columns else {},
    }
    (OUT / "dataset_444_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    (TABLES / "dataset_444_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")

    doc = f"""# Объединённый датасет 444 (real 160 + LEAK_TESTS 84 + synthetic 200)

## Состав
- **real 160**: 130 benign / 30 leak (M1, `data/datasets/m1/`);
- **LEAK_TESTS 84**: 0 benign / 84 leak (`доказательство/LEAK_TESTS/`, M1-разбиение, `data/leak_tests/`; у LEAK_048 5 Full-GC точек — явный single-segment fallback `SHORT_M1_SINGLE_SEGMENT`; у LEAK_081/082 K>8 объединены до K=8 как `MERGED_DENSE_M1`);
- **synthetic 200**: 100 leak / 100 benign (`data/synthetic/`, M1; G1/Q/F аналитические признаки получены существующим `DetectorCli` на минимальных синтетических Full-GC бандлах; G2/G3 недоступны → `*_status_missing=1`, значения не фабрикуются).
- **Итого:** {checks['n_total']} = **{checks['n_benign']} benign / {checks['n_leak']} leak**; групп `group_key`: {checks['n_groups']} ({checks['groups_by_source']}).
- `group_key`: real — исходный `scenario_class` (65 групп), LEAK_TESTS — `LT_<scenario_id>` (84 группы), synthetic — `family` (20 групп).

## Файлы (`data/datasets/m1_444/`)
- `dataset_444_A2_b`, `dataset_444_B2_bd`, `dataset_444_C2_bdmask`, `dataset_444_D_b_d_hs_he_mask` (CSV+Parquet): служебные поля + признаки (8 / 16 / 24 / 42);
- `dataset_444_service_fields.csv`;
- `dataset_444_analytic_features.csv/.parquet` — 147 аналитических признаков G1/G2/G3/Q/F по всем 444 строкам;
- `dataset_444_checks.json`; описание — этот файл.

## Проверки
- mask/padding проверяются в тестах; признаков NaN нет; analytic_no_nan={checks['analytic_no_nan']};
- G1 missing по источникам: `{checks['G1_status_missing_by_source']}`;
- G2 missing: `{checks['G2_status_missing_by_source']}`;
- G3 missing: `{checks['G3_status_missing_by_source']}`.
"""
    (OUT / "DATA_FORMAT_M1_444.md").write_text(doc, encoding="utf-8")
    print(json.dumps({k: v for k, v in checks.items() if k not in ("variants",)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
