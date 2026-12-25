"""Phase 4 - build and validate the supervised fingerprint datasets (A/B/C).

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase4_dataset.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dataset import (  # noqa: E402
    REQUIRED_SERVICE_FIELDS,
    SERVICE_FIELDS,
    VARIANT_FILES,
    build_dataset_bundle,
    sha256_file,
)
from features.fingerprint import feature_column_names  # noqa: E402
from ingestion import DATASETS_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402

K = 8
P4_TABLES = ensure_dir(TABLES_DIR / "phase4")
ensure_dir(DATASETS_DIR)


def main() -> None:
    merged_segments = pd.read_csv(PROCESSED_DIR / "merged_segments_k8.csv")
    merge_loss = pd.read_csv(PROCESSED_DIR / "merge_loss_k8.csv")
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")

    bundle = build_dataset_bundle(
        merged_segments_df=merged_segments,
        merge_loss_df=merge_loss,
        manifest_df=manifest,
        K=K,
    )
    print("Dataset checks:")
    print(json.dumps(bundle.checks, ensure_ascii=False, indent=2))
    assert bundle.checks["all_checks_passed"], "Dataset validation failed"

    files_info = {}
    for variant, fname in VARIANT_FILES.items():
        df = bundle.frames[variant]
        csv_path = DATASETS_DIR / f"{fname}.csv"
        parquet_path = DATASETS_DIR / f"{fname}.parquet"
        df.to_csv(csv_path, index=False)
        df.to_parquet(parquet_path, index=False)
        files_info[variant] = {
            "csv": csv_path.name,
            "parquet": parquet_path.name,
            "sha256_csv": sha256_file(csv_path),
            "sha256_parquet": sha256_file(parquet_path),
            "rows": int(len(df)),
            "cols": int(df.shape[1]),
            "feature_columns": feature_column_names(K, variant),
        }

    # service-only table for convenience / joins
    bundle.service.to_csv(DATASETS_DIR / "dataset_service_fields.csv", index=False)
    bundle.service.to_parquet(DATASETS_DIR / "dataset_service_fields.parquet", index=False)

    dataset_manifest = {
        "K": K,
        "n_windows_in_manifest": int(len(manifest)),
        "n_samples_in_dataset": int(len(bundle.service)),
        "excluded_windows": [],
        "variants": files_info,
        "service_fields": SERVICE_FIELDS,
        "required_service_fields": REQUIRED_SERVICE_FIELDS,
        "label_counts": {str(k): int(v) for k, v in bundle.service["label"].value_counts().sort_index().items()},
        "data_quality_counts": {str(k): int(v) for k, v in bundle.service["data_quality"].value_counts().items()},
        "checks": bundle.checks,
    }
    # list any manifest windows excluded from dataset (should be none in corpus)
    excluded = sorted(set(manifest["sample_id"]) - set(bundle.service["sample_id"]))
    dataset_manifest["excluded_windows"] = excluded
    with open(DATASETS_DIR / "dataset_manifest.json", "w", encoding="utf-8") as fh:
        json.dump(dataset_manifest, fh, ensure_ascii=False, indent=2)
    with open(P4_TABLES / "dataset_checks.json", "w", encoding="utf-8") as fh:
        json.dump(bundle.checks, fh, ensure_ascii=False, indent=2)

    # quality counts table
    q = (
        bundle.service.groupby(["data_quality", "label_name", "source_group"])
        .size()
        .reset_index(name="n_windows")
    )
    q.to_csv(P4_TABLES / "dataset_quality_counts.csv", index=False)

    # summary per variant
    summary_rows = []
    for variant, fname in VARIANT_FILES.items():
        df = bundle.frames[variant]
        feat_cols = feature_column_names(K, variant)
        summary_rows.append(
            {
                "variant": variant,
                "file_base": fname,
                "n_rows": len(df),
                "n_features": len(feat_cols),
                "feature_names": ";".join(feat_cols),
                "n_service_fields": len([c for c in df.columns if c in SERVICE_FIELDS]),
                "n_leak": int((df["label"] == 1).sum()),
                "n_benign": int((df["label"] == 0).sum()),
                "n_quality_not_ok": int((df["data_quality"] != "OK").sum()),
                "n_nan": int(df.isna().sum().sum()),
                "feature_std_overall_min": float(df[feat_cols].std().min()),
                "feature_std_overall_max": float(df[feat_cols].std().max()),
            }
        )
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(P4_TABLES / "dataset_variant_summary.csv", index=False)
    print("\nVariant summary:")
    print(summary_df.drop(columns=["feature_names"]).to_string(index=False))

    # feature statistics per label for variant C (service columns excluded)
    C = bundle.frames["C"]
    feat_cols = feature_column_names(K, "C")
    stats = C.groupby("label_name")[feat_cols].agg(["mean", "std", "min", "max"]).T
    stats.to_csv(P4_TABLES / "variant_C_feature_stats_by_label.csv")

    # first-segment slope distribution table (useful for report)
    b1 = C[["sample_id", "label_name", "family", "source_group", "b_1", "d_1", "m_1", "original_segment_count", "merge_count", "data_quality"]]
    b1.to_csv(P4_TABLES / "dataset_C_summary_table.csv", index=False)

    # data format description
    fmt = f"""# Формат датасета ML Stage-1 (K={K})

## Файлы

Каталог `ml-research/data/datasets/`:

| Файл | Вариант | Признаки | Размерность |
|---|---|---|---:|
| `dataset_A_b.csv` / `.parquet` | A: только наклоны | `b_1..b_{K}` | {K} |
| `dataset_B_bd.csv` / `.parquet` | B: наклоны + длительности | `b_1..b_{K}, d_1..d_{K}` | {2*K} |
| `dataset_C_bdmask.csv` / `.parquet` | C: наклоны + длительности + маска | `b_1..b_{K}, d_1..d_{K}, m_1..m_{K}` | {3*K} |
| `dataset_service_fields.csv` / `.parquet` | только служебные поля всех {len(bundle.service)} окон | — | — |
| `dataset_manifest.json` | метаданные, SHA-256, проверки | — | — |

Все три варианта содержат **одни и те же {len(bundle.service)} окон в одинаковом порядке** (порядок `windows_manifest.csv`: `benign_v10a_c01..c08`, `controlling-stake`, `newtests_full`).

## Служебные поля (НЕ передавать классификатору как признаки)

Обязательные: `sample_id`, `scenario_id`, `run_id`, `family`, `label`, `K`, `original_segment_count`, `merge_count`, `data_quality`.

Дополнительные служебные (только для анализа/группировки/аудита): `group_key`, `scenario_class`, `source_batch`, `source_group`, `label_name`, `n_points`, `window_duration_s`, `ambiguity_flags`, `quality_flags`, `merge_quality_status`, `merge_quality_flags`, `sum_d_norm`.

- `label`: 1 = Leak, 0 = Benign.
- `family`: крупное семейство (для `benign_v10a`/`newtests_full` — `scenario_class`; для `controlling-stake` — `cs_benign` / `cs_leak`).
- `group_key`: `scenario_class` — ключ группировки для GroupKFold (65 групп), чтобы параметрические повторы одного механизма не попадали одновременно в train и test.
- `K`: рабочее значение {K}.
- `original_segment_count`: N сегментов после change-point detection (до объединения).
- `merge_count`: число шагов контролируемого объединения (0, если N ≤ K).
- `data_quality`: `OK` (156 окон), `MERGED_DEGRADED` (1 окно, `BENIGN_082`), `EXCESSIVE_SEGMENTS` (3 окна, `BENIGN_040`, `BENIGN_051`, `BENIGN_098`). Недостаточные/некорректные окна в датасет не включаются и не считаются benign (в текущем корпусе таких нет; минимум 14 точек Full GC).
- `sum_d_norm`: сумма нормированных длительностей реальных сегментов (должна быть 1.0).
- Строковые поля-флаги (`ambiguity_flags`, `quality_flags`, `merge_quality_flags`) могут быть пустыми; при чтении CSV в pandas используйте `keep_default_na=False` (или заполняйте пустые значения), чтобы пустая строка не превращалась в NaN. Числовые признаки и обязательные служебные поля NaN не содержат.

## Признаки

Позиции 1..{K} идут в **исходном временном порядке сегментов** (не сортируются по наклону). Для окна с N' = `original_segment_count - merge_count` реальными сегментами:

- `b_i`: Theil–Sen наклон i-го сегмента, **МиБ/мин**; для `i > N'` равно 0 (padding).
- `d_i`: нормированная длительность `duration_i / T`, `Σ d_i = 1`; для `i > N'` равно 0 (padding).
- `m_i`: маска, 1 для реального сегмента, 0 для padding. Маска обязательна: реальный нулевой наклон (`b_i = 0`, `m_i = 1`) отличается от отсутствующего сегмента (`b_i = 0`, `m_i = 0`).
- A = `[b]`, B = `[b, d]`, C = `[b, d, m]`.
- `scenario_id`, `run_id`, `family`, `group_key`, `label` и остальные служебные поля **запрещено** использовать как входные признаки.

## Проверки (выполнены, см. `dataset_checks.json`)

- {len(bundle.service)} строк, `sample_id` уникальны, порядок одинаков во всех вариантах;
- NaN отсутствуют;
- маска совпадает с числом реальных сегментов; хвосты `b` и `d` после N' равны нулю;
- `|Σ d_i − 1| ≤ 1e-8` (фактически {bundle.checks['sum_d_norm_max_abs_error']:.2e});
- признаки не пересекаются со служебными полями;
- размерности: A={K}, B={2*K}, C={3*K}.

## Воспроизведение

```powershell
ml-research\\.venv\\Scripts\\python.exe -X utf8 ml-research\\experiments\\phase4_dataset.py
```
"""
    with open(DATASETS_DIR / "DATA_FORMAT.md", "w", encoding="utf-8") as fh:
        fh.write(fmt)
    print("Wrote", DATASETS_DIR / "DATA_FORMAT.md")


if __name__ == "__main__":
    main()
