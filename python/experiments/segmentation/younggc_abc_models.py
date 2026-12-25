"""New ABC model package: A1-A3 (reuse old OOF/ evals; copy A3 models), B1-B5, C1-C3.

Feature sets:
A1 = YG_M1_only
A2 = G1+YG_M1
A3 = G1+YG_M1+F_all
B1 = YG_M1+F1
B2 = YG_M1+F3_window
B3 = YG_M1+F3_per_ygc
B4 = YG_M1+F5_uptime
B5 = YG_M1+F6
C1 = YG_M1+F3_per_ygc+F6
C2 = YG_M1+F1_last+F3_per_ygc
C3 = YG_M1+F5_uptime+F6
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EXP_DIR))
sys.path.insert(0, str(ROOT / "src"))

from younggc_g1_f_ablation import (  # noqa: E402
    SEED,
    eval_one,
    make_folds,
    make_rf_pipeline,
)
from models import make_catboost  # noqa: E402

DATA_DIR = ROOT / "data" / "new_collection_20261220"
FEAT_DIR = ROOT / "data" / "new_collection_20261220_ablation_ygc_g1_f"
OLD_TABLES = ROOT / "reports" / "tables" / "younggc_g1_f_ablation_20261221"
OLD_MODELS = ROOT / "models" / "younggc_g1_f_ablation_20261221"
OUT_TABLES = ROOT / "reports" / "tables" / "younggc_abc_models_20261221"
OUT_MODELS = ROOT / "models" / "younggc_abc_models_20261221"
OUT_TABLES.mkdir(parents=True, exist_ok=True)
OUT_MODELS.mkdir(parents=True, exist_ok=True)


def build_sets(blocks: dict) -> dict:
    G1 = blocks["G1"]
    YG = blocks["YG_M1"]
    F1 = blocks["F1"]
    F3_MAIN = "f3_positive_oldgen_delta_over_window_share_xmx"
    F3_PERYGC = "f3_positive_oldgen_delta_per_ygc_share_xmx"
    F5 = ["f5_object_age_p95_log1p", "f5_object_age_median_log1p"]
    F5_UPTIME = ["f5_object_age_p95_over_jvm_uptime"]
    F6 = blocks["F6"]
    return {
        "A1": {"name": "YG_M1_only", "cols": YG},
        "A2": {"name": "G1+YG_M1", "cols": G1 + YG},
        "A3": {"name": "G1+YG_M1+F_all", "cols": G1 + YG + F1 + [F3_MAIN] + F5 + F6},
        "B1": {"name": "YG_M1+F1", "cols": YG + F1},
        "B2": {"name": "YG_M1+F3_window", "cols": YG + [F3_MAIN]},
        "B3": {"name": "YG_M1+F3_per_ygc", "cols": YG + [F3_PERYGC]},
        "B4": {"name": "YG_M1+F5_uptime", "cols": YG + F5_UPTIME},
        "B5": {"name": "YG_M1+F6", "cols": YG + F6},
        "C1": {"name": "YG_M1+F3_per_ygc+F6", "cols": YG + [F3_PERYGC] + F6},
        "C2": {"name": "YG_M1+F1_last+F3_per_ygc", "cols": YG + [F1[0]] + [F3_PERYGC]},
        "C3": {"name": "YG_M1+F5_uptime+F6", "cols": YG + F5_UPTIME + F6},
    }


REUSE_MAP = {"A1": "YG_M1_only", "A2": "G1+YG_M1", "A3": "G1+YG_M1+F_all"}
REUSE_NAMES = {v: k for k, v in REUSE_MAP.items()}


def fit_final_for_set(model_id: str, cols: list[str], X: pd.DataFrame, y: np.ndarray, best_iter: int):
    cb_path = OUT_MODELS / f"catboost_{model_id}_final.cbm"
    rf_path = OUT_MODELS / f"random_forest_{model_id}_final.joblib"
    cb = make_catboost(seed=SEED, iterations=int(best_iter))
    cb.fit(X, y, verbose=False)
    cb.save_model(str(cb_path))
    rf = make_rf_pipeline(seed=SEED)
    rf.fit(X, y)
    joblib.dump(rf, rf_path)
    return cb_path, rf_path


def main():
    t_start = time.perf_counter()
    meta = pd.read_csv(DATA_DIR / "dataset_228_service_fields.csv")
    df = pd.read_csv(FEAT_DIR / "dataset_ablation_features.csv")
    info = json.loads((FEAT_DIR / "feature_columns.json").read_text(encoding="utf-8"))
    df = df.set_index("sample_id").loc[meta["sample_id"]].reset_index()
    y = meta["label"].to_numpy(int)
    sets = build_sets(info["blocks"])
    for mid, spec in sets.items():
        miss = [c for c in spec["cols"] if c not in df.columns]
        assert not miss, (mid, miss)

    # load old results for A1/A2/A3 reuse
    old_main = pd.read_csv(OLD_TABLES / "metrics_main.csv")
    old_loso = pd.read_csv(OLD_TABLES / "metrics_loso_by_source.csv")
    old_oof = pd.read_csv(OLD_TABLES / "oof_predictions.csv")
    old_fb = pd.read_csv(OLD_TABLES / "fold_best_iterations.csv")
    old_all = pd.read_csv(OLD_TABLES / "metrics_all.csv")

    metric_rows, pred_rows, best_rows = [], [], []
    for mid in ["A1", "A2", "A3"]:
        old_name = REUSE_MAP[mid]
        sub = old_main[old_main["feature_set"] == old_name].copy()
        sub["feature_set"] = mid
        metric_rows.extend(sub.to_dict("records"))
        sub_l = old_loso[old_loso["feature_set"] == old_name].copy()
        sub_l["feature_set"] = mid
        metric_rows.extend(sub_l.to_dict("records"))
        sub_oof = old_oof[old_oof["feature_set"] == old_name].copy()
        sub_oof["feature_set"] = mid
        pred_rows.extend(sub_oof.to_dict("records"))
        sub_fb = old_fb[old_fb["feature_set"] == old_name].copy()
        sub_fb["feature_set"] = mid
        best_rows.extend(sub_fb.to_dict("records"))
    print("reused old results for A1,A2,A3 rows:", len(metric_rows), "oof:", len(pred_rows), flush=True)

    protocols = ["family", "mechanism", "loso"]
    folds_by_protocol = {}
    for protocol in protocols:
        folds, desc = make_folds(meta, y, protocol)
        folds_by_protocol[protocol] = desc
        fold_rows = []
        for fold, (tr, te) in enumerate(folds):
            for i in tr:
                fold_rows.append({"protocol": protocol, "fold": fold, "split": "train", "sample_id": meta.iloc[i]["sample_id"]})
            for i in te:
                fold_rows.append({"protocol": protocol, "fold": fold, "split": "test", "sample_id": meta.iloc[i]["sample_id"]})
        pd.DataFrame(fold_rows).to_csv(OUT_TABLES / f"outer_folds_{protocol}.csv", index=False)

    new_ids = ["B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]
    for idx, mid in enumerate(new_ids, 1):
        spec = sets[mid]
        cols = spec["cols"]
        X = df[cols].copy()
        print(f"\n=== [{idx}/{len(new_ids)}] {mid}: {spec['name']} ({len(cols)} features) ===", flush=True)
        for protocol in protocols:
            folds, desc = make_folds(meta, y, protocol)
            t0 = time.perf_counter()
            rows, preds, best = eval_one(mid, cols, protocol, folds, meta, X, y)
            metric_rows.extend(rows)
            pred_rows.extend(preds)
            best_rows.extend(best)
            # incremental save
            pd.DataFrame(metric_rows).to_csv(OUT_TABLES / "metrics_all.csv", index=False)
            pd.DataFrame(pred_rows).to_csv(OUT_TABLES / "oof_predictions.csv", index=False)
            pd.DataFrame(best_rows).to_csv(OUT_TABLES / "fold_best_iterations.csv", index=False)
            for rr in [r for r in rows if r.get("protocol") == protocol]:
                print(f"  {protocol:9s} {rr['model']:12s} F1={rr['F1']:.3f} PR-AUC={rr['PR_AUC']:.3f} "
                      f"ROC-AUC={rr['ROC_AUC']:.3f} TPR={rr['TPR']:.3f} FPR={rr['FPR']:.3f} "
                      f"elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    # normalize tables: feature_name mapping + save
    id_to_name = {mid: spec["name"] for mid, spec in sets.items()}
    mdf = pd.DataFrame(metric_rows)
    mdf = mdf.drop_duplicates(subset=["feature_set", "protocol", "model", "held_out_source"], keep="last")
    mdf["feature_name"] = mdf["feature_set"].map(id_to_name)
    mdf.to_csv(OUT_TABLES / "metrics_all.csv", index=False)
    main_df = mdf[mdf["protocol"].isin(protocols)].copy()
    main_df.to_csv(OUT_TABLES / "metrics_main.csv", index=False)
    loso_df = mdf[mdf["protocol"] == "loso_by_source"].copy()
    loso_df.to_csv(OUT_TABLES / "metrics_loso_by_source.csv", index=False)
    pdf = pd.DataFrame(pred_rows)
    pdf = pdf.drop_duplicates(subset=["feature_set", "protocol", "model", "sample_id"], keep="last")
    pdf["feature_name"] = pdf["feature_set"].map(id_to_name)
    pdf.to_csv(OUT_TABLES / "oof_predictions.csv", index=False)
    fbdf = pd.DataFrame(best_rows)
    fbdf = fbdf.drop_duplicates(subset=["feature_set", "protocol", "model", "fold"], keep="last")
    fbdf["feature_name"] = fbdf["feature_set"].map(id_to_name)
    fbdf.to_csv(OUT_TABLES / "fold_best_iterations.csv", index=False)

    # deltas vs A1 and A2 maybe
    # (relative to A1 YG_M1_only)
    core1 = main_df[main_df["feature_set"] == "A1"].set_index(["protocol", "model"])
    d_rows = []
    for r in main_df.to_dict("records"):
        key = (r["protocol"], r["model"])
        if key in core1.index:
            cr = core1.loc[key]
            d = {"feature_set": r["feature_set"], "feature_name": r["feature_name"],
                 "protocol": r["protocol"], "model": r["model"]}
            for k in ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "BalancedAccuracy", "Brier"]:
                d[f"delta_{k}"] = float(r[k] - cr[k])
            d_rows.append(d)
    pd.DataFrame(d_rows).to_csv(OUT_TABLES / "ablation_deltas_vs_A1.csv", index=False)

    # feature_sets / summary
    fsinfo = {}
    for mid, spec in sets.items():
        cols = spec["cols"]
        fsinfo[mid] = {
            "name": spec["name"], "n_features": len(cols), "columns": cols,
            "nan_fraction": float(df[cols].isna().to_numpy().mean()),
            "any_nan_rows": int(df[cols].isna().any(axis=1).sum()),
        }
    (OUT_TABLES / "feature_sets.json").write_text(json.dumps(fsinfo, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "package": "younggc_abc_models_20261221",
        "n_rows": int(len(meta)), "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "feature_sets": {k: {"name": v["name"], "n_features": v["n_features"],
                             "nan_fraction": v["nan_fraction"], "any_nan_rows": v["any_nan_rows"]}
                         for k, v in fsinfo.items()},
        "protocols": folds_by_protocol,
        "reused_oof_sets": REUSE_MAP,
        "elapsed_sec": round(time.perf_counter() - t_start, 1),
    }
    (OUT_TABLES / "training_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # final models for all IDs
    fbdf = pd.DataFrame(best_rows)
    model_meta = {"experiment": "younggc_abc_models_20261221", "models": {}}
    for mid in ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]:
        spec = sets[mid]
        cols = spec["cols"]
        if mid == "A3":
            # copy existing final models; do not retrain
            src_cb = OLD_MODELS / "catboost_G1_YG_M1_F_all_final.cbm"
            src_rf = OLD_MODELS / "random_forest_G1_YG_M1_F_all_final.joblib"
            dst_cb = OUT_MODELS / "catboost_A3_final.cbm"
            dst_rf = OUT_MODELS / "random_forest_A3_final.joblib"
            shutil.copy2(src_cb, dst_cb)
            shutil.copy2(src_rf, dst_rf)
            old_meta = json.loads((OLD_MODELS / "model_metadata.json").read_text(encoding="utf-8"))
            best_iter = int(old_meta["catboost"]["iterations"])
            note = "copied existing final models from younggc_g1_f_ablation_20261221; OOF/eval reused"
            fit_flag = False
        else:
            subset_fb = fbdf[(fbdf["feature_set"] == mid) & (fbdf["model"] == "catboost")]
            best_iter = int(round(float(subset_fb["best_iteration"].median()))) if len(subset_fb) else 150
            best_iter = max(20, min(best_iter, 300))
            X = df[cols].copy()
            dst_cb, dst_rf = fit_final_for_set(mid, cols, X, y, best_iter)
            note = "final model fit on all 228 rows; OOF/eval reused for A1/A2" if mid in ("A1", "A2") else "final model fit on all 228 rows"
            fit_flag = True
        model_meta["models"][mid] = {
            "feature_name": spec["name"],
            "n_features": len(cols),
            "feature_columns": cols,
            "catboost_file": str(dst_cb.relative_to(ROOT)).replace("\\", "/"),
            "random_forest_file": str(dst_rf.relative_to(ROOT)).replace("\\", "/"),
            "catboost_iterations": int(best_iter),
            "catboost_feature_weights": "not used",
            "random_forest_pipeline": "FeatureUnion[SimpleImputer(strategy=median, keep_empty_features=True), MissingIndicator(features='all')] + RandomForestClassifier(n_estimators=400,max_depth=4,min_samples_leaf=2,class_weight=balanced_subsample)",
            "oof_eval_source": "reused from younggc_g1_f_ablation_20261221" if mid in ("A1", "A2", "A3") else "trained/evaluated in this package",
            "final_fit_performed": bool(fit_flag),
            "note": note,
        }
    (OUT_MODELS / "model_metadata.json").write_text(json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_MODELS / "feature_columns.json").write_text(
        json.dumps({mid: sets[mid]["cols"] for mid in ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("ALL DONE elapsed", round(time.perf_counter() - t_start, 1), "s", flush=True)


if __name__ == "__main__":
    main()
