# Java Memory Leak Detection from JVM Telemetry

Author: Petr Avdiyants (NamerPRO)
Group: M8O-206SV-25
Moscow Aviation Institute
Email: mail@namerpro.me
GitHub: https://github.com/NamerPRO

## Overview

This repository is a consolidated release of my research and engineering work on detecting memory leaks in Java applications from JVM, JMX, and container telemetry. The pipeline covers telemetry collection, controlled Java scenario applications, time series preprocessing and segmentation, feature extraction, dataset construction, model training, and external evaluation.

The research stage treats the problem as a stage-1 detection problem: it estimates the probability that a telemetry window or scenario contains a memory leak. It does not replace stage-2 diagnostics based on heap dumps, JFR recordings, or code inspection.

The release contains five kinds of material:

- `python/` - telemetry stand, ML research library, feature extraction, training and evaluation scripts, experiment scripts, and helper tools.
- `java/` - the Gradle Java telemetry laboratory, scenario applications, detector prototypes, and analysis helpers.
- `datasets/` - tabular datasets, feature tables, service fields, diagnostics, split manifests, and dataset metadata.
- `models/` - trained model artifacts and model metadata.
- `metrics/` - metrics, predictions, calibration tables, and experiment summaries in CSV, JSON, and JSONL form.
- `configs/` - feature definitions, evaluation protocols, training manifests, environment snapshots, requirements, and scenario YAML files.

Identical files were included once, based on SHA-256. When the same artifact was shared by several packages, one canonical copy was kept. Content that differed between revisions is preserved in folders such as `python/experiments/legacy_revisions/`, `java/jvm_telemetry_lab/legacy_20261218/`, and `models/earlier_build_20261223/`.

## Final HEAPHERO-12 package

The final deliverable is the HEAPHERO-12 model family in `models/heaphero_hh12/`. It is a self-contained inference package:

- `models/heaphero_hh12/predict.py` - CLI for inference.
- `models/heaphero_hh12/config/feature_columns.json` - the 12 feature columns.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG__HH12/` - logistic regression with median imputation and standardization.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG_XGBOOST_50_50__HH12/` - probability average of logistic regression and XGBoost, weights 0.5 and 0.5.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12/` - probability average of logistic regression and RandomForest, weights 0.5 and 0.5.
- `models/heaphero_hh12/models/HEAPHERO_LOGREG_CATBOOST_50_50__HH12/` - probability average of logistic regression and CatBoost, weights 0.5 and 0.5.

The 12 features consist of 10 compact signals derived from HeapHero publications (heap velocity, stochastic deviation, allocation rate, allocation spikes, maximum GC pause, GC pause share, GC recovery efficiency, post-GC old-gen baseline slope, old-gen promotion velocity, and thread count slope) and 2 analogies for non-heap zones (Metaspace velocity and off-heap residual slope). Formulas are in `configs/heaphero_hh12/feature_formulas.json`.

All four models were trained on the same 300 scenarios: 150 load-matched training scenarios and 150 extended scenarios, 75 leak and 75 benign in each half. The decision threshold is fixed at 0.5 and was not tuned on external tests. The ensembles use a fixed probability average without a learned meta-model or test-time calibration.

Key results at threshold 0.5, F1 / ROC-AUC:

| Model | Train300 OOF | old228 |
|---|---|---|
| LogReg | 0.719 / 0.866 | 0.814 / 0.879 |
| LogReg + XGBoost 50/50 | 0.855 / 0.942 | 0.853 / 0.887 |
| LogReg + RandomForest 50/50 | 0.847 / 0.930 | 0.833 / 0.878 |
| LogReg + CatBoost 50/50 | 0.875 / 0.946 | 0.840 / 0.880 |

Detailed tables are in `metrics/heaphero_hh12/` (`metrics_oof_train300.csv`, `metrics_external_all.csv`, `old228_by_domain_metrics.csv`, `predictions_oof_train300.csv`, `predictions_external_all.csv`, `summary.json`). The external evaluation also covers old75, old75_clean, old153, reverse90, ABSTH90, ABSTH30, and controlling_stake subsets.

Because identical component files are stored once, the shared logistic regression artifact is kept in the CatBoost folder and resolved by `predict.py` from sibling model folders. This behaviour is implemented in `resolve_component` in `models/heaphero_hh12/predict.py`.

The earlier HEAPHERO compact base-model study is kept for reference in `models/heaphero_compact/` (HH10 and HH12 CatBoost, RandomForest, and XGBoost artifacts) and `metrics/heaphero_compact/`. It should be read as an ablation and baseline study, not as the final model family. The HH12 RandomForest file from that study is the same artifact as the final RandomForest component and is stored once in `models/heaphero_hh12/models/`.

## Other experiment lines

- Clean-419 Heap and Metaspace: 419 scenarios after removing mixed, unconfirmed, and off-heap rows from the 444-scenario dataset. Datasets are in `datasets/clean_419_heap_metaspace/`, models in `models/clean_419_heap_metaspace/`, metrics in `metrics/clean_419_heap_metaspace/`, and code in `python/experiments/clean_419/`.
- Corrected-444: the 444-scenario dataset with corrected labels and grouping. Datasets are in `datasets/corrected_444/`, models in `models/corrected_444/`, metrics in `metrics/corrected_444/`, and code in `python/experiments/dataset_444/`.
- Original M1 444 material: datasets in `datasets/m1_444/`, models in `models/m1_444/` and `models/m1_444_v1/`, metrics in `metrics/m1_444/original_v1/`, and earlier model metadata in `models/m1_analytic/` and `models/m1/`.
- Control tests: 100 independent scenarios (50 leak and 50 benign, including 14 with native or off-heap components). Data are in `datasets/control_tests/`, metrics in `metrics/control_tests/`, and scripts in `python/experiments/load_robustness/`. On the full 100-scenario control set at threshold 0.5, the best clean-419 models reach F1 0.824 and ROC-AUC 0.813 for CatBoost and F1 0.837 and ROC-AUC 0.910 for RandomForest; the overall summary is in `metrics/summary/final_metrics_summary.csv`.
- Load robustness studies: load correction, load ablation, load-matched training and evaluation, load equalization, load-robust v3 and v4 protocols, and isolation forest checks. Datasets are under `datasets/load_correction/`, `datasets/load_even/`, `datasets/loadmatched/`, `datasets/load_robust/`, `datasets/load_invariant_features/`, `datasets/isolation_forest/`, `datasets/controlling_stake/`, and `datasets/absth_reverse_f6_stress/`. Models and metrics use matching topic folders under `models/` and `metrics/`.
- Learned stacking of LogReg and XGBoost: code in `python/experiments/stacking/stacking_experiment.py`, meta-model in `models/stacking/meta_model.json`, metrics in `metrics/stacking/`. The fixed 50/50 probability average remains the final ensemble choice; the learned stacker did not improve old228 F1.
- Young GC segmentation and PRECOG-style baselines: datasets in `datasets/young_gc_segments/`, `datasets/precog_young_gc_segments/`, and `datasets/precog/`; models in `models/younggc_abc/`, `models/younggc_g1_f_ablation/`, and `models/precog/`; metrics in `metrics/experiments/younggc_abc_models_20261221/`, `metrics/experiments/younggc_g1_f_ablation_20261221/`, and `metrics/experiments/precog_20261222/`.
- Residual and trend features, retraining on old153 and ABSTH30, new-collection experiments, and per-experiment tables: datasets under `datasets/resid_trend/`, `datasets/retrain_old153/`, `datasets/new_collection/`, `datasets/unified_features/`; models under `models/resid_trend/`, `models/retrain_old153/`, `models/new_collection/`, `models/new_collection_no_m1b/`; per-experiment metrics under `metrics/experiments/`.
- Earlier research phases (segmentation, fingerprinting, synthetic corpus, M1 datasets): core code in `python/ml_research/src/`, experiments in `python/experiments/segmentation/`, datasets in `datasets/ml_research/`, metrics in `metrics/experiments/phase1/`, `phase2/`, `phase3/`, `phase4/`, `phase5_stage8/`, `phase5_stage9/`, `attempt_2/`, and `metrics/experiments/m1/`.

## Directory layout

```text
PRAKTIKA_2026_RELEASE/
  README.md
  .gitignore
  python/
    telemetry/            Python telemetry stand (bundles, catalog, collector, control, detector, export, storage)
    ml_research/          Core ML research library (ingestion, preprocessing, segmentation, features, dataset, models, evaluation) and tests
    heaphero/             HEAPHERO-12 feature extraction and training/evaluation scripts
    abstention/           Abstention guard calibration and inference scripts
    training/             Training entry points for clean-419 and corrected-444
    experiments/          Experiment scripts grouped by topic
    tools/                Analysis, checksum checks, collection, packaging, plotting, document generators, runner scripts
  java/
    jvm_telemetry_lab/    Gradle project: lab appkit, telemetry collector, detector prototypes, scenario applications
    analysis_tools/       Java/JVM analysis helper sources and shell scripts
    synthetic_scenarios/  Synthetic scenario Java sources (200 files)
  datasets/               Tabular datasets grouped by topic
  models/                 Trained models grouped by topic
  metrics/                Metrics, predictions, and experiment summaries grouped by topic
  configs/                Feature definitions, protocols, manifests, environments, requirements, scenario YAML files
```

## Data included

The `datasets/` tree contains tabular data in CSV, Parquet, JSONL, TSV, and CSV.GZ form together with JSON metadata such as dataset checks, split summaries, feature columns, and manifests.

- `datasets/heaphero/` - HEAPHERO-12 training and evaluation tables: `training/` has train300, loadmatched150, and extended150 features, service fields, and diagnostics; `evaluation/` has old228, reverse90, ABSTH90, and controlling_stake new and legacy tables plus `extraction_validation.json`.
- `datasets/clean_419_heap_metaspace/`, `datasets/corrected_444/`, and `datasets/m1_444/` - main scenario datasets, excluded rows, source-group tables, and raw window series tables used by the M1 pipeline.
- `datasets/control_tests/` - the 100-scenario control dataset and its manifests.
- `datasets/load_robust/`, `datasets/loadmatched/`, `datasets/load_even/`, `datasets/load_correction/`, `datasets/load_invariant_features/`, `datasets/controlling_stake/`, `datasets/absth_reverse_f6_stress/`, `datasets/isolation_forest/`, `datasets/new_collection/`, `datasets/resid_trend/`, `datasets/retrain_old153/`, `datasets/unified_features/`, and `datasets/precog/` - experiment-specific feature tables and split manifests.
- `datasets/ml_research/` - segmentation and early-phase datasets, including processed windows, segments, base dataset variants, synthetic datasets, and audit tables.
- `datasets/young_gc_segments/` and `datasets/precog_young_gc_segments/` - segment indexes and summaries.

Raw telemetry is not included. In particular, JFR recordings (`.jfr`), run logs, per-run folders, `bundle.json` and `raw_samples.jsonl` dumps, virtual environments, caches, compiled classes, screenshots, reports, articles, and other documents were intentionally excluded. The repository stores the tabular datasets, trained models, metrics, configurations, and source code that are needed to inspect and use the results.

## Running

The final inference package uses Python 3.14 and the pinned environment in `configs/heaphero_hh12/requirements-lock.txt`. From the repository root:

```bash
python -m pip install -r configs/heaphero_hh12/requirements-lock.txt
python models/heaphero_hh12/predict.py --model logreg_xgboost --input datasets/heaphero/evaluation/features_old228.csv --output predictions.csv
```

Supported model aliases are `logreg`, `logreg_xgboost`, `logreg_random_forest`, and `logreg_catboost`; full model IDs are also accepted. Add `--jsonl` to write JSONL instead of CSV. The input table must contain the 12 columns listed in `models/heaphero_hh12/config/feature_columns.json`; `sample_id` is used as the row identifier when present. The output columns are `sample_id`, `model_id`, `probability`, `threshold`, `prediction`, and `verdict`.

Other requirements files:

- `configs/requirements_ml_research.txt` - research library, experiments, and tests.
- `configs/requirements_training.txt` - training environment for the clean-419 and corrected-444 pipelines.
- `python/telemetry/requirements.txt` - Python telemetry stand.
- `configs/load_robust/requirements-lock.txt` - load-robust v3 package environment.
- `configs/heaphero_compact/environment.json` and `configs/heaphero_hh12/environment.json` - captured interpreter and library versions.

The Java telemetry laboratory is a Gradle project in `java/jvm_telemetry_lab/` (`build.gradle`, `settings.gradle`, `gradle.properties`, wrapper scripts, sources under `java/src/`, and runner scripts under `scripts/`). The build file configures `java/src` and `java/test` source sets and targets JDK 24 with Gradle 9.9 or newer. Scenario applications are under `java/src/apps/`; the appkit, telemetry collector, and detector prototypes are under `java/src/lab/`.

The research scripts in `python/experiments/`, `python/heaphero/`, and `python/ml_research/` are archival experiment drivers from the original workspace. They keep their original assumptions about input corpus paths and were not rewritten for the release layout. The final inference CLI above is the supported entry point for running the released models, and `configs/` documents the feature definitions, thresholds, and protocols used by the experiments.

## Reproducibility notes

- All metrics use a fixed 0.5 probability threshold unless a table explicitly reports another threshold or a calibrated variant.
- Model artifacts are scikit-learn/joblib, CatBoost, and XGBoost JSON files; metadata JSON files describe features, parameters, thresholds, and training corpora.
- SHA-256 deduplication was applied across code, datasets, models, metrics, and configs.
- Some shared model artifacts live in a single canonical topic folder. The final HEAPHERO-12 package resolves shared components as described above.
- The dataset tables keep the original column names and scenario identifiers from the source packages.
