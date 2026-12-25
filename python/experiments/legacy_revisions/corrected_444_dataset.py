"""Build the corrected 444 dataset: canonical family/mechanism grouping and balanced sources.

Corrections vs the first 444 version:
* LEAK_TESTS grouping: no longer group_key = scenario_id; canonical mechanism
  components are computed from co-occurring mechanisms in combination fields,
  so all variants of one mechanism stay together; separate family_id / mechanism_id.
* Balanced analysis sources (both classes in every source, no duplicated rows):
    real_v10      = 100 benign_v10a + 84 LEAK_TESTS leak runs (184)
    real_challenge= 25+5 benign and 25+5 leak from controlling-stake+newtests (60)
    synthetic     = 100 benign + 100 leak (200)
  `provenance_source` keeps original real_160 / leak_tests / synthetic origin.
* Synthetic analytic features v2: G1/G2/G3/Q/F all computed from synthetic
  telemetry bundles (ObjectCount/OldObjectSample added), no missing-channel flags.
* Cross-source mechanism overlap audit and canonical IDs saved.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import DATASETS_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402

K = 8
OUT = ensure_dir(ROOT / "data" / "corrected_444")
OLD = DATASETS_DIR / "m1_444"
LEAK_ROOT = ROOT.parent.parent / "proof" / "LEAK_TESTS"

SUFFIX = {"A2": "A2_b", "B2": "B2_bd", "C2": "C2_bdmask", "D": "D_b_d_hs_he_mask"}


def parse_combination(comb: str | float) -> list[str]:
    if not isinstance(comb, str) or not comb.strip():
        return []
    tokens = []
    for part in comb.split(","):
        p = part.strip()
        if p.startswith("single:"):
            p = p[len("single:"):]
        if p:
            tokens.append(p)
    return tokens


def load_lt_metadata() -> dict[str, dict]:
    out = {}
    for p in sorted(LEAK_ROOT.glob("LEAK_*/metadata.json")):
        meta = json.loads(p.read_text(encoding="utf-8"))
        out[p.parent.name] = meta
    return out


def main() -> None:
    svc = pd.read_csv(OLD / "dataset_444_service_fields.csv")
    assert len(svc) == 444
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv").set_index("sample_id")
    lt_meta = load_lt_metadata()
    assert len(lt_meta) == 84

    # canonical family, mechanism tokens, provenance
    families, tokens_list = [], []
    provenance, analysis_source = [], []
    for r in svc.itertuples():
        sid = r.sample_id
        prov = str(r.source_group)  # real_160 / leak_tests / synthetic
        if prov not in ("real_160", "leak_tests", "synthetic"):
            raise ValueError((sid, prov))
        provenance.append(prov)
        if prov == "real_160":
            orig = manifest.loc[sid]
            fam = str(orig["family"])
            toks = parse_combination(orig["combination"])
            src_sub = str(orig["source_group"])
            ana = "real_v10" if src_sub == "benign_v10a" else "real_challenge"
        elif prov == "leak_tests":
            meta = lt_meta.get(sid, {})
            fam = str(meta.get("scenario_class", "leak_tests"))
            toks = parse_combination(meta.get("combination", ""))
            if not toks:
                toks = [str(x).strip() for x in (meta.get("leak_types") or []) if str(x).strip()]
            ana = "real_v10"
        else:
            fam = str(r.family)
            toks = [f"SYN::{fam}"]
            ana = "synthetic"
        families.append(fam)
        tokens_list.append(toks)
        analysis_source.append(ana)
    svc["provenance_source"] = provenance
    svc["analysis_source"] = analysis_source
    svc["family_id"] = families
    svc["mechanism_tokens"] = [";".join(t) for t in tokens_list]

    # union-find over mechanism tokens across real+leak_tests (and synthetic self-tokens)
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for toks in tokens_list:
        for t in toks:
            find(t)
        for t in toks[1:]:
            union(toks[0], t)
    comp_members = defaultdict(list)
    for t in list(parent):
        comp_members[find(t)].append(t)
    # deterministic representative: alphabetically first token of component
    comp_rep = {root: sorted(members)[0] for root, members in comp_members.items()}
    mech_ids = []
    for toks in tokens_list:
        if not toks:
            mech_ids.append("UNKNOWN")
        else:
            root = find(toks[0])
            mech_ids.append("MECH::" + comp_rep[root])
    svc["mechanism_id"] = mech_ids
    svc["group_key_legacy"] = svc["group_key"].astype(str)
    svc["group_key_family"] = svc["family_id"]
    svc["group_key_mechanism"] = svc["mechanism_id"]
    svc["group_key_source"] = svc["analysis_source"]
    svc["group_key"] = svc["mechanism_id"]
    svc.to_csv(OUT / "dataset_444_service_fields.csv", index=False)

    # features (M1 unchanged values, reload by source file to keep exact order)
    variant_info = {}
    for v in ["A2", "B2", "C2", "D"]:
        fcols = feature_column_names_v2(K, v)
        old_feat = pd.read_csv(OLD / f"dataset_444_{SUFFIX[v]}.csv")
        assert old_feat["sample_id"].tolist() == svc["sample_id"].tolist()
        df = pd.concat([svc.reset_index(drop=True), old_feat[fcols].reset_index(drop=True)], axis=1)
        fname = f"dataset_444_{SUFFIX[v]}"
        df.to_csv(OUT / f"{fname}.csv", index=False)
        df.to_parquet(OUT / f"{fname}.parquet", index=False)
        variant_info[v] = {"file_base": fname, "n_rows": len(df), "n_features": len(fcols), "feature_columns": fcols}

    # analytic features: real/leak_tests from existing, synthetic from v2 (all channels)
    an_real = pd.read_csv(PROCESSED_DIR / "analytic" / "analytic_features_real.csv")
    an_lt = pd.read_csv(ROOT / "data" / "leak_tests" / "leak_tests_analytic_features.csv")
    an_syn = pd.read_csv(ROOT / "data" / "synthetic" / "v2" / "synthetic_analytic_features_v2.csv")
    an_all = pd.concat([an_real, an_lt, an_syn], ignore_index=True)
    for c in ANALYTIC_FEATURE_COLUMNS:
        if c not in an_all.columns:
            an_all[c] = 0.0
    an_all = an_all.set_index("sample_id").reindex(svc["sample_id"]).reset_index()
    assert an_all[ANALYTIC_FEATURE_COLUMNS].notna().all().all()
    meta_cols = svc[["sample_id", "label", "label_name", "family_id", "provenance_source", "analysis_source", "mechanism_id"]].copy()
    meta_cols = meta_cols.rename(columns={"family_id": "family"})
    an_out = meta_cols.merge(an_all[["sample_id"] + ANALYTIC_FEATURE_COLUMNS], on="sample_id", how="left")
    assert an_out[ANALYTIC_FEATURE_COLUMNS].notna().all().all()
    an_out.to_csv(OUT / "dataset_444_analytic_features.csv", index=False)
    an_out.to_parquet(OUT / "dataset_444_analytic_features.parquet", index=False)

    # audits
    fam_counts = svc["family_id"].value_counts().to_dict()
    mech_counts = svc["mechanism_id"].value_counts().to_dict()
    source_counts = svc.groupby("analysis_source")["label"].agg(n="size", n_leak="sum").reset_index()
    source_counts["n_benign"] = source_counts["n"] - source_counts["n_leak"]
    prov_counts = svc.groupby("provenance_source")["label"].agg(n="size", n_leak="sum").reset_index()
    prov_counts["n_benign"] = prov_counts["n"] - prov_counts["n_leak"]
    # cross-source mechanism token overlap
    tokens_by_prov = {p: set() for p in ["real_160", "leak_tests", "synthetic"]}
    for prov, toks in zip(provenance, tokens_list):
        tokens_by_prov[prov].update(toks)
    overlap = {
        "real_160_vs_leak_tests": sorted(tokens_by_prov["real_160"] & tokens_by_prov["leak_tests"]),
        "real_160_vs_synthetic": sorted(tokens_by_prov["real_160"] & tokens_by_prov["synthetic"]),
        "leak_tests_vs_synthetic": sorted(tokens_by_prov["leak_tests"] & tokens_by_prov["synthetic"]),
    }
    checks = {
        "n_rows": int(len(svc)),
        "n_benign": int((svc["label"] == 0).sum()),
        "n_leak": int((svc["label"] == 1).sum()),
        "provenance_counts": prov_counts.to_dict(orient="records"),
        "analysis_source_counts": source_counts.to_dict(orient="records"),
        "n_family_groups": len(fam_counts),
        "n_mechanism_groups": len(mech_counts),
        "family_group_sizes": fam_counts,
        "mechanism_group_sizes": mech_counts,
        "cross_source_mechanism_token_overlap": overlap,
        "n_mechanism_components": len(comp_members),
        "component_members": {"MECH::" + comp_rep[root]: sorted(members) for root, members in comp_members.items()},
        "analytic_features_n": len(ANALYTIC_FEATURE_COLUMNS),
        "analytic_no_nan": bool(not an_out[ANALYTIC_FEATURE_COLUMNS].isna().any().any()),
        "synthetic_g2_status_missing": int(an_out.loc[an_out["provenance_source"] == "synthetic", "g2_status_missing"].sum()),
        "synthetic_g3_status_missing": int(an_out.loc[an_out["provenance_source"] == "synthetic", "g3_status_missing"].sum()),
        "variants": variant_info,
        "n_points_total": int(svc["n_points"].sum()),
    }
    (OUT / "corrected_dataset_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    (TABLES_DIR / "corrected_444").mkdir(parents=True, exist_ok=True)
    (TABLES_DIR / "corrected_444" / "corrected_dataset_checks.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in checks.items() if k not in ("variants", "component_members", "family_group_sizes", "mechanism_group_sizes")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
