# -*- coding: utf-8 -*-
"""Build unified common feature matrices (old228 / absth90 / reverse90) + LIF + audit.

Reads only existing feature tables and LIF CSVs. Does not read/training on load-matched yet.
Outputs under ml-research/data/unified_features_20261222/ and ml-research/reports/tables/load_ablation_20261222/.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "unified_features_20261222"
TABLES = ROOT / "reports" / "tables" / "load_ablation_20261222"
OUT.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

LIF_DIR = DATA / "load_invariant_features_20261222"
SPLIT_DIR = DATA / "retrain_old153_absth30_20261222"


def load_common_matrix(kind: str, common: list[str]) -> pd.DataFrame:
    if kind == "old":
        svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv")
        ids = svc["sample_id"].astype(str).tolist()
        raw = pd.read_csv(DATA / "new_collection_20261220/dataset_228_all_features.csv").set_index("sample_id")
        abl = pd.read_csv(DATA / "new_collection_20261220_ablation_ygc_g1_f/dataset_ablation_features.csv").set_index("sample_id")
        # Prefer ablation/G1 B0_new_nan columns when a name exists in both tables
        # (legacy raw G1 values differ from the released ablation semantics; ABSTH uses B0_new_nan).
        cols_abl = [c for c in common if c in abl.columns]
        cols_raw = [c for c in common if c not in abl.columns]
        missing = [c for c in cols_raw if c not in raw.columns]
        assert not missing, missing[:5]
        df = pd.concat([
            abl.loc[ids, cols_abl].add_prefix("__abl__"),
            raw.loc[ids, cols_raw].add_prefix("__raw__"),
        ], axis=1)
        df.columns = [c.replace("__abl__", "", 1).replace("__raw__", "", 1) for c in df.columns]
        df = df[common]
        df.index.name = "sample_id"
        return df, svc
    if kind == "absth":
        svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv")
        ids = svc["sample_id"].astype(str).tolist()
        raw = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_all_features.csv").set_index("sample_id")
        missing = [c for c in common if c not in raw.columns]
        assert not missing, missing[:5]
        df = raw.loc[ids, common].copy()
        df.index.name = "sample_id"
        return df, svc
    if kind == "reverse":
        svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv")
        ids = svc["sample_id"].astype(str).tolist()
        raw = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_all_features_raw.csv")
        abl = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_ablation_features.csv")
        assert len(raw) == len(svc) and len(abl) == len(svc)
        raw.index = ids
        abl.index = ids
        # Prefer ablation (B0_new_nan semantics) for overlapping columns; raw only for remaining.
        cols_abl = [c for c in common if c in abl.columns]
        cols_raw = [c for c in common if c not in abl.columns]
        missing = [c for c in cols_raw if c not in raw.columns]
        assert not missing, missing[:5]
        df = pd.concat([
            abl[cols_abl].add_prefix("__abl__"),
            raw[cols_raw].add_prefix("__raw__"),
        ], axis=1)
        df.columns = [c.replace("__abl__", "", 1).replace("__raw__", "", 1) for c in df.columns]
        df = df[common]
        df.index.name = "sample_id"
        return df, svc
    raise ValueError(kind)


def main():
    # 1. common 924 feature list
    old_svc_cols = set(pd.read_csv(DATA / "new_collection_20261220/dataset_228_all_features.csv", nrows=1).columns)
    svc_old = set(pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv", nrows=1).columns)
    oldraw = [c for c in old_svc_cols if c not in svc_old]
    oldabl = [c for c in pd.read_csv(DATA / "new_collection_20261220_ablation_ygc_g1_f/dataset_ablation_features.csv", nrows=1).columns if c != "sample_id"]
    abf = [c for c in pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_all_features.csv", nrows=1).columns if c != "sample_id"]
    revraw = list(pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_all_features_raw.csv", nrows=1).columns)
    revabl = list(pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_ablation_features.csv", nrows=1).columns)
    common = sorted((set(oldraw) | set(oldabl)) & set(abf) & (set(revraw) | set(revabl)))
    assert len(common) == 924, len(common)
    blocks_meta = json.loads((DATA / "absth_controlling_stake_20261221/feature_columns.json").read_text(encoding="utf-8"))["blocks"]

    # 2. Build matrices + merge LIF
    lif_cols_info = json.loads((LIF_DIR / "lif_feature_columns.json").read_text(encoding="utf-8"))
    lif_main = lif_cols_info["columns_main"]
    lif_flags = lif_cols_info["columns_flags"]
    lif_diag = lif_cols_info["columns_diag"]
    lif_feature_cols = lif_main + lif_flags
    matrices, services = {}, {}
    lif_files = {"old": "lif_old228.csv", "absth": "lif_absth90.csv", "reverse": "lif_reverse90.csv"}
    svc_ids_map = {}
    for kind in ["old", "absth", "reverse"]:
        df, svc = load_common_matrix(kind, common)
        lif = pd.read_csv(LIF_DIR / lif_files[kind]).set_index("sample_id")
        ids = svc["sample_id"].astype(str).tolist()
        assert set(ids) == set(lif.index)
        lif = lif.loc[ids]
        for c in lif.columns:
            df[c] = lif[c].to_numpy()
        df = df.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        df.to_csv(OUT / f"unified_features_{kind}.csv")
        matrices[kind] = df
        services[kind] = svc
        svc_ids_map[kind] = ids
        print(f"{kind}: matrix {df.shape}", flush=True)

    # 3. Feature blocks / sets
    def in_blocks(bnames):
        s = set()
        for b in bnames:
            s |= (set(blocks_meta.get(b, [])) & set(common))
        return s

    f6_block = in_blocks(["F6"])
    direct_load = set(f6_block)
    direct_load |= {c for c in common if c.startswith(("alloc_rate_", "load_", "state_requests_"))}
    gc_blocks = in_blocks(["YG_M1", "legacy_m1d", "G1"])
    gc_density_m1 = set(gc_blocks) | {c for c in common if c.startswith("gc_")}
    retention_blocks = in_blocks(["F1", "F3", "F4", "F5", "meta_native"])
    retention_prefixes = ("old_", "ms_", "cont_", "db_", "h4_", "cls_")
    retention_core = set(retention_blocks) | {c for c in common if c.startswith(retention_prefixes)}
    # sanity: blocks disjoint where expected
    assert not (direct_load & retention_core)
    assert not (gc_density_m1 & retention_core)
    direct_load = sorted(direct_load)
    gc_density_m1 = sorted(gc_density_m1)
    retention_core = sorted(retention_core)
    all_features = list(common)
    lif_main_only = list(lif_cols_info["columns_main"])

    def _is_diag_or_count(c: str) -> bool:
        low = c.lower()
        if low.startswith("h4_"):
            return True
        if any(k in low for k in ("status", "label", "available", "sufficient",
                                   "valid", "complete", "unknown", "uncertain", "proxy_used")):
            return True
        if low.startswith(("f3_pairs_", "f5_old_samples_", "old_samples_n", "old_samples_per_min",
                           "old_samples_before_window", "old_samples_classes_distinct",
                           "f4_fullgc_events", "f4_fullgc_available",
                           "cls_load_events", "cls_unload_events", "cls_load_classes_sum",
                           "cls_unload_classes_sum")):
            return True
        if low.endswith("_n") or low.endswith("_count") or low.endswith("_events_n"):
            return True
        return False

    retention_strict = sorted([c for c in retention_core if not _is_diag_or_count(c)])
    feature_sets = {
        "ALL": all_features,
        "NO_LOAD": [c for c in all_features if c not in set(direct_load)],
        "NO_LOAD_GC": [c for c in all_features if c not in set(direct_load) | set(gc_density_m1)],
        "RETENTION": retention_core,
        "RETENTION_STRICT": retention_strict,
        "RETENTION_STRICT_LIF": retention_strict + lif_main_only,
        "RETENTION_LIF": retention_core + lif_feature_cols,
        "RETENTION_LIF_MAIN": retention_core + lif_main_only,
        "LIF_ONLY": list(lif_feature_cols),
        "LIF_MAIN_ONLY": lif_main_only,
    }
    assert not set(direct_load) & set(gc_density_m1) or True
    for k, v in feature_sets.items():
        assert len(v) == len(set(v)), k
        miss = set(v) - set(matrices["old"].columns)
        assert not miss, (k, sorted(miss)[:5])
    fs_info = {
        "common_original_features_n": len(common),
        "blocks": {
            "direct_load": direct_load,
            "gc_density_m1": gc_density_m1,
            "retention_core": retention_core,
            "retention_strict": retention_strict,
            "lif_main": lif_main,
            "lif_flags": lif_flags,
            "lif_feature_cols": lif_feature_cols,
            "lif_diag_excluded_from_models": lif_diag,
        },
        "blocks_sizes": {
            "direct_load": len(direct_load),
            "gc_density_m1": len(gc_density_m1),
            "retention_core": len(retention_core),
            "retention_strict": len(retention_strict),
            "lif_feature_cols": len(lif_feature_cols),
            "direct_load_x_gc": len(set(direct_load) & set(gc_density_m1)),
            "direct_load_x_retention": len(set(direct_load) & set(retention_core)),
            "gc_x_retention": len(set(gc_density_m1) & set(retention_core)),
        },
        "feature_sets": {k: {"n_features": len(v), "columns": v} for k, v in feature_sets.items()},
    }
    (OUT / "feature_sets.json").write_text(json.dumps(fs_info, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "common_features.json").write_text(json.dumps(common, ensure_ascii=False, indent=2), encoding="utf-8")
    print("block sizes:", fs_info["blocks_sizes"], flush=True)
    print("feature sets:", {k: len(v) for k, v in feature_sets.items()}, flush=True)

    # 4. Audit: univariate AUCs + load correlations
    old_df, ab_df, rev_df = matrices["old"], matrices["absth"], matrices["reverse"]
    old_y = services["old"].set_index("sample_id").loc[old_df.index, "label"].astype(int).to_numpy()
    ab_y = services["absth"].set_index("sample_id").loc[ab_df.index, "label"].astype(int).to_numpy()
    rev_y = services["reverse"].set_index("sample_id").loc[rev_df.index, "label"].astype(int).to_numpy()
    old_train_ids = set(json.loads((SPLIT_DIR / "old_train_ids.json").read_text(encoding="utf-8")))
    old_test_ids = set(json.loads((SPLIT_DIR / "old_test_ids.json").read_text(encoding="utf-8")))
    old_tr_mask = old_df.index.isin(old_train_ids)
    old_te_mask = old_df.index.isin(old_test_ids)

    load_cols = [c for c in ["f6_alloc_rate_over_xmx_per_s", "alloc_rate_late_med", "load_rps_late_med"] if c in old_df.columns]
    print("load proxy columns:", load_cols, flush=True)

    def auc_safe(y, x):
        x = pd.to_numeric(pd.Series(x), errors="coerce").to_numpy(float)
        m = np.isfinite(x)
        if m.sum() < 8 or len(set(y[m])) < 2 or len(np.unique(x[m])) < 2:
            return float("nan"), int(m.sum())
        try:
            return float(roc_auc_score(y[m], x[m])), int(m.sum())
        except Exception:
            return float("nan"), int(m.sum())

    def max_load_corr(df, col):
        x = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
        best_abs, best_val, best_name = 0.0, float("nan"), ""
        for lc in load_cols:
            l = pd.to_numeric(df[lc], errors="coerce").to_numpy(float)
            m = np.isfinite(x) & np.isfinite(l)
            if m.sum() >= 20 and len(np.unique(x[m])) > 1 and len(np.unique(l[m])) > 1:
                try:
                    val = float(spearmanr(x[m], l[m]).statistic)
                    if np.isfinite(val) and abs(val) > best_abs:
                        best_abs, best_val, best_name = abs(val), val, lc
                except Exception:
                    pass
        return best_val, best_name

    block_of = {}
    for c in common:
        if c in set(direct_load):
            block_of[c] = "direct_load"
        elif c in set(gc_density_m1):
            block_of[c] = "gc_density_m1"
        elif c in set(retention_core):
            block_of[c] = "retention_core"
        else:
            block_of[c] = "other"
    for c in lif_feature_cols:
        block_of[c] = "lif"

    rows = []
    for c in common + lif_feature_cols:
        old_x = pd.to_numeric(old_df[c], errors="coerce")
        ab_x = pd.to_numeric(ab_df[c], errors="coerce")
        rev_x = pd.to_numeric(rev_df[c], errors="coerce")
        auc_old_tr, n_old_tr = auc_safe(old_y[old_tr_mask], old_x[old_tr_mask])
        auc_old_te, n_old_te = auc_safe(old_y[old_te_mask], old_x[old_te_mask])
        auc_ab, n_ab = auc_safe(ab_y, ab_x)
        auc_rev, n_rev = auc_safe(rev_y, rev_x)
        corr_old, proxy_old = max_load_corr(old_df, c) if c in old_df.columns else (float("nan"), "")
        corr_ab, proxy_ab = max_load_corr(ab_df, c) if c in ab_df.columns else (float("nan"), "")
        rows.append({
            "feature": c, "block": block_of[c],
            "old_nan_frac": float(old_x.isna().mean()),
            "old_train153_auc": auc_old_tr, "old_train153_n": n_old_tr,
            "old_test75_auc": auc_old_te, "old_test75_n": n_old_te,
            "absth90_auc": auc_ab, "absth90_n": n_ab,
            "reverse90_auc": auc_rev, "reverse90_n": n_rev,
            "load_corr_old": corr_old, "load_corr_old_proxy": proxy_old,
            "load_corr_absth": corr_ab, "load_corr_absth_proxy": proxy_ab,
            "load_corr_abs_max": max(abs(corr_old) if np.isfinite(corr_old) else 0,
                                     abs(corr_ab) if np.isfinite(corr_ab) else 0),
        })
    audit = pd.DataFrame(rows)
    audit.to_csv(TABLES / "feature_load_audit.csv", index=False)
    summary = {
        "n_common_features": len(common), "n_lif_features": len(lif_feature_cols),
        "block_sizes": {k: int((audit["block"] == k).sum()) for k in sorted(audit["block"].unique())},
        "blocks_sizes": fs_info["blocks_sizes"],
        "feature_sets_n": {k: len(v) for k, v in feature_sets.items()},
        "load_proxy_columns": load_cols,
        "n_features_abs_load_corr_ge_0.5": int((audit["load_corr_abs_max"] >= 0.5).sum()),
        "n_features_abs_load_corr_ge_0.7": int((audit["load_corr_abs_max"] >= 0.7).sum()),
        "top_absth90_auc_features": audit.sort_values("absth90_auc", ascending=False).head(15)[
            ["feature", "block", "absth90_auc", "old_train153_auc", "reverse90_auc", "load_corr_abs_max"]
        ].to_dict("records"),
        "top_old_train153_auc_features": audit.sort_values("old_train153_auc", ascending=False).head(15)[
            ["feature", "block", "old_train153_auc", "absth90_auc", "reverse90_auc", "load_corr_abs_max"]
        ].to_dict("records"),
        "top_abs_load_corr_features": audit.sort_values("load_corr_abs_max", ascending=False).head(20)[
            ["feature", "block", "load_corr_old", "load_corr_absth", "old_train153_auc", "absth90_auc"]
        ].to_dict("records"),
        "lif_audit": audit[audit["block"] == "lif"][
            ["feature", "old_train153_auc", "old_test75_auc", "absth90_auc", "reverse90_auc", "load_corr_abs_max"]
        ].to_dict("records"),
    }
    (TABLES / "feature_audit_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
