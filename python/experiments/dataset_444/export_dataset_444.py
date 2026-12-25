"""Export the self-contained DATASET_444 folder (DATA + IMAGES) for the 444 models.

DATA contains all model-ready tables fed to E1-E6 / CatBoost+RF models
(combined 444 dataset + analytic G1/G2/G3/Q/F) plus source tables.
IMAGES contains 444 M1 segmentation pictures: 160 real + 84 LEAK_TESTS + 200 synthetic.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from visualization import plot_m1_window  # noqa: E402

PROJECT = ROOT.parent
OUT = PROJECT / "DATASET_444"
DATA = OUT / "DATA"
IMAGES = OUT / "IMAGES"
D444 = ROOT / "data" / "datasets" / "m1_444"


def copy_dir_files(src: Path, dst: Path, pattern: str = "*") -> int:
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(src.glob(pattern)):
        if p.is_file():
            shutil.copy2(p, dst / p.name)
            n += 1
    return n


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (DATA / "sources").mkdir(parents=True, exist_ok=True)
    IMAGES.mkdir(parents=True, exist_ok=True)

    # ---- model-ready DATA (444) ----
    copy_dir_files(D444, DATA)
    # source tables
    real_dir = DATA / "sources" / "real_160"
    leak_dir = DATA / "sources" / "leak_tests_84"
    syn_dir = DATA / "sources" / "synthetic_200"
    copy_dir_files(ROOT / "data" / "datasets" / "m1", real_dir)
    copy_dir_files(ROOT / "data" / "processed" / "analytic", real_dir / "analytic")
    copy_dir_files(ROOT / "data" / "processed", real_dir / "manifest", "windows_manifest.csv")
    copy_dir_files(ROOT / "data" / "processed", real_dir / "timeseries", "windows_timeseries.parquet")
    copy_dir_files(ROOT / "data" / "leak_tests", leak_dir)
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_m1_dataset_*")
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_analytic_features*")
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_manifest.*")
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_m1_segments.csv")
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_series.csv")
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_ground_truth_segments.csv")
    copy_dir_files(ROOT / "data" / "synthetic", syn_dir, "synthetic_m1_segmentation_results.csv")
    copy_dir_files(ROOT / "models" / "m1_444_models", DATA / "model_metadata", "*metadata.json")

    # ---- IMAGES ----
    seg_root = ROOT / "reports" / "figures" / "phase2" / "segmentation"
    n_real = copy_dir_files(seg_root, IMAGES / "real_160", "*.png")
    n_syn = copy_dir_files(seg_root / "synthetic", IMAGES / "synthetic_200", "*.png")

    # generate 84 LEAK_TESTS M1 segmentation images
    leak_img_dir = IMAGES / "leak_tests_84"
    leak_img_dir.mkdir(parents=True, exist_ok=True)
    svc = pd.read_csv(ROOT / "data" / "leak_tests" / "leak_tests_dataset_service_fields.csv").set_index("sample_id")
    series = pd.read_csv(ROOT / "data" / "leak_tests" / "leak_tests_series.csv")
    segs = pd.read_csv(ROOT / "data" / "leak_tests" / "leak_tests_m1_segments.csv")
    n_leak = 0
    for sid in svc.index:
        s = series[series["sample_id"] == sid].sort_values("point_index")
        g = segs[segs["sample_id"] == sid].sort_values("segment_index")
        from segmentation.attempt2 import SegmentV2
        seg_objs = []
        for r in g.itertuples():
            # reconstruct minimal SegmentV2 from saved table via as_dict-compatible namedtuple/dict
            from types import SimpleNamespace
            seg_objs.append(SimpleNamespace(
                start_idx=int(r.start_idx), end_idx=int(r.end_idx), segment_type=str(r.segment_type),
                slope_mib_per_min=float(r.slope_mib_per_min), intercept_mib=float(r.intercept_mib),
                t_start_s=float(r.t_start_s), t_end_s=float(r.t_end_s),
                duration_s=float(r.duration_s), duration_norm=float(r.duration_norm),
                heap_start_obs_mib=float(r.heap_start_obs_mib), heap_end_obs_mib=float(r.heap_end_obs_mib),
                heap_start_fit_mib=float(r.heap_start_fit_mib), heap_end_fit_mib=float(r.heap_end_fit_mib),
                robust_rmse_mib=float(r.robust_rmse_mib),
                heap_min_obs_mib=float(r.heap_min_obs_mib), heap_max_obs_mib=float(r.heap_max_obs_mib),
            ))
        plot_m1_window(
            sample_id=sid,
            label_name="leak",
            family=str(svc.loc[sid, "scenario_class"]),
            t_rel_s=s["t_rel_s"].to_numpy(float),
            heap_mib=s["heap_mib"].to_numpy(float),
            segments=seg_objs,
            output_path=leak_img_dir / f"{sid}.png",
            subtitle=f"LEAK_TESTS M1; n={len(s)}; K={len(seg_objs)}; heap {s['heap_mib'].iloc[0]:.1f}->{s['heap_mib'].iloc[-1]:.1f} MiB",
        )
        n_leak += 1

    # images index
    svc_all = pd.read_csv(D444 / "dataset_444_service_fields.csv")
    rows = []
    for source, folder, label, frame in [
        ("real_160", "real_160", None, svc_all[svc_all["source_group"] == "real_160"]),
        ("leak_tests_84", "leak_tests_84", "leak", svc.reset_index()),
        ("synthetic_200", "synthetic_200", None, pd.read_csv(ROOT / "data" / "synthetic" / "synthetic_manifest.csv")),
    ]:
        for _, r in frame.iterrows():
            sid = r["sample_id"]
            if source == "synthetic_200":
                stem = str(r["file_stem"])
                fname = f"{stem}.png"
                label_name = str(r["label_name"])
                family = str(r["family"])
            else:
                fname = f"{sid}.png"
                label_name = str(r["label_name"]) if "label_name" in r else str(label)
                family = str(r["family"])
            rows.append({
                "source": source, "sample_id": sid, "label_name": label_name,
                "family": family, "image": f"IMAGES/{folder}/{fname}",
                "exists": (IMAGES / folder / fname).exists(),
            })
    img_index = pd.DataFrame(rows)
    img_index.to_csv(OUT / "IMAGES_INDEX.csv", index=False)
    assert img_index["exists"].all()

    counts = {
        "real_160": n_real, "leak_tests_84": n_leak, "synthetic_200": n_syn,
        "images_total": n_real + n_leak + n_syn,
        "data_model_ready_files": len(list(DATA.glob("*.*"))),
        "images_index_rows": len(img_index),
    }
    readme = f"""# DATASET_444 — данные и изображения для объединённых моделей (CatBoost + RandomForest)

Структура:
- `DATA/` — готовые таблицы, которые скармливались моделям E1–E6 / E5_F / E6_F на 444 окнах:
  - `dataset_444_service_fields.csv` — служебные поля и метки 444 окон (230 benign / 214 leak);
  - `dataset_444_A2_b.csv/.parquet`, `dataset_444_B2_bd`, `dataset_444_C2_bdmask`, `dataset_444_D_b_d_hs_he_mask` — M1-отпечатки (8/16/24/42 признака) + служебные поля;
  - `dataset_444_analytic_features.csv/.parquet` — 147 аналитических признаков G1/G2/G3/Q/F (F_i) по всем 444;
  - `dataset_444_checks.json`, `DATA_FORMAT_M1_444.md`;
  - `DATA/sources/real_160/`, `leak_tests_84/`, `synthetic_200/` — исходные таблицы по трём источникам (включая манифесты, M1-сегменты/ряды, аналитические признаки);
  - `DATA/model_metadata/` — метаданные обученных на 444 CatBoost/RF моделей (признаки/параметры).
- `IMAGES/` — 444 картинки M1-сегментации:
  - `real_160/` — 160 реальных окон;
  - `leak_tests_84/` — 84 leak-сценария LEAK_TESTS;
  - `synthetic_200/` — 200 синтетических сценариев (имена с `_leak`/`_benign`).
- `IMAGES_INDEX.csv` — индекс всех 444 изображений (source, sample_id, label, family, путь).

Проверка: изображений {counts['images_total']} (160 + 84 + 200), строк в индексе {counts['images_index_rows']}, файлов model-ready в `DATA/` {counts['data_model_ready_files']}.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print(counts)


if __name__ == "__main__":
    main()
