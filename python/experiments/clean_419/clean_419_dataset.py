"""Build clean Heap+Metaspace dataset 419 from corrected 444 after exclusions.

Excluded (stored separately):
  OFFHEAP/NATIVE leaks (9): LEAK_050..056, LEAK_097, LEAK_100
  OFFHEAP benign (7): BENIGN_032..036, BENIGN_076, BENIGN_092
  Mixed/outside-scope/unconfirmed leaks (9): LEAK_044..047, LEAK_021..022, LEAK_079..080, LEAK_094
Kept mixed metaspace+threads with verified ClassLoader/Metaspace contribution: LEAK_096.

Mechanism grouping fixed: leak mechanisms use union-find components; benign
scenarios are grouped by primary mechanism token, avoiding the 90-row
AllocationChurn mega-group.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import ensure_dir  # noqa: E402

SRC = ROOT / "data" / "corrected_444"
OUT = ensure_dir(ROOT / "data" / "clean_419")
EXCL_OUT = ensure_dir(ROOT / "data" / "clean_419_excluded")
K = 8
SUFFIX = {"A2": "A2_b", "B2": "B2_bd", "C2": "C2_bdmask", "D": "D_b_d_hs_he_mask"}

EXCLUDE_OFFHEAP_LEAKS = [f"LEAK_{i:03d}" for i in [50, 51, 52, 53, 54, 55, 56, 97, 100]]
EXCLUDE_OFFHEAP_BENIGN = [f"BENIGN_{i:03d}" for i in [32, 33, 34, 35, 36, 76, 92]]
EXCLUDE_MIXED_UNCONFIRMED = [f"LEAK_{i:03d}" for i in [44, 45, 46, 47, 21, 22, 79, 80, 94]]
ALL_EXCLUDED = set(EXCLUDE_OFFHEAP_LEAKS + EXCLUDE_OFFHEAP_BENIGN + EXCLUDE_MIXED_UNCONFIRMED)


def improve_mechanisms(df: pd.DataFrame) -> tuple[pd.Series, dict]:
    tokens = [str(t).split(";") if pd.notna(t) and str(t) else [] for t in df["mechanism_tokens"]]
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    # union-find only among leak scenarios (Heap/Metaspace leak mechanisms)
    for lab, toks in zip(df["label"].to_numpy(int), tokens):
        if lab != 1 or not toks:
            continue
        for t in toks:
            find(t)
        for t in toks[1:]:
            union(toks[0], t)
    comp = defaultdict(list)
    for t in list(parent):
        comp[find(t)].append(t)
    rep = {r: sorted(m)[0] for r, m in comp.items()}
    ids = []
    for lab, toks, fam in zip(df["label"].to_numpy(int), tokens, df["family_id"]):
        if lab == 1:
            if toks:
                ids.append("MECH::" + rep[find(toks[0])])
            else:
                ids.append("MECH::" + str(fam))
        else:
            primary = toks[0] if toks else str(fam)
            ids.append("BENIGN::" + primary)
    sizes = pd.Series(ids).value_counts().to_dict()
    return pd.Series(ids, index=df.index), {"n_groups": len(sizes), "max_group": max(sizes.values()), "sizes": sizes}


def main() -> None:
    svc = pd.read_csv(SRC / "dataset_444_service_fields.csv")
    assert len(svc) == 444
    assert set(EXCLUDE_OFFHEAP_LEAKS) <= set(svc.loc[svc.label == 1, "sample_id"])
    assert set(EXCLUDE_OFFHEAP_BENIGN) <= set(svc.loc[svc.label == 0, "sample_id"])
    assert set(EXCLUDE_MIXED_UNCONFIRMED) <= set(svc.loc[svc.label == 1, "sample_id"])
    assert len(ALL_EXCLUDED) == 25

    excluded = svc[svc["sample_id"].isin(ALL_EXCLUDED)].copy()
    excluded["exclusion_reason"] = np.select(
        [
            excluded["sample_id"].isin(EXCLUDE_OFFHEAP_LEAKS),
            excluded["sample_id"].isin(EXCLUDE_OFFHEAP_BENIGN),
            excluded["sample_id"].isin(EXCLUDE_MIXED_UNCONFIRMED),
        ],
        ["offheap_native_leak", "offheap_benign", "mixed_or_unconfirmed_not_heap_metaspace"],
        default="?",
    )
    excluded.to_csv(EXCL_OUT / "excluded_444_rows.csv", index=False)
    for reason in ["offheap_native_leak", "offheap_benign", "mixed_or_unconfirmed_not_heap_metaspace"]:
        excluded[excluded["exclusion_reason"] == reason].to_csv(EXCL_OUT / f"excluded_{reason}.csv", index=False)

    keep = svc[~svc["sample_id"].isin(ALL_EXCLUDED)].copy().reset_index(drop=True)
    assert len(keep) == 419
    assert keep["sample_id"].is_unique
    assert keep["label"].value_counts().to_dict() == {0: 223, 1: 196}, keep["label"].value_counts().to_dict()
    # scope domain
    md = keep["memory_domain"].fillna("").astype(str)
    scope = []
    for _, r in keep.iterrows():
        if r["provenance_source"] == "synthetic":
            scope.append("heap_synthetic")
        elif r["provenance_source"] == "real_160":
            scope.append("heap")
        else:
            scope.append(md.loc[r.name] if md.loc[r.name] else "heap")
    keep["scope_domain"] = scope
    # improved mechanism group
    new_mech, mech_info = improve_mechanisms(keep)
    keep["mechanism_id"] = new_mech
    keep["group_key_mechanism"] = keep["mechanism_id"]
    keep["group_key"] = keep["mechanism_id"]
    keep["group_key_family"] = keep["family_id"]
    keep["group_key_source"] = keep["analysis_source"]
    # note LEAK_096
    keep["scope_note"] = ""
    keep.loc[keep["sample_id"] == "LEAK_096", "scope_note"] = (
        "mixed metaspace+threads; ClassLoader/Metaspace verified: metaspace used 14.4->38.7 MiB, "
        "G1 S=0.374, G3 ATTRIBUTED ([B + ConcurrentHashMap$Node); thread leak present too"
    )
    keep.to_csv(OUT / "dataset_419_service_fields.csv", index=False)

    # feature files filter from corrected 444 variants
    vinfo = {}
    for v in ["A2", "B2", "C2", "D"]:
        fcols = feature_column_names_v2(K, v)
        df = pd.read_csv(SRC / f"dataset_444_{SUFFIX[v]}.csv")
        df = df[~df["sample_id"].isin(ALL_EXCLUDED)].reset_index(drop=True)
        assert df["sample_id"].tolist() == keep["sample_id"].tolist()
        out = pd.concat([keep.reset_index(drop=True), df[fcols].reset_index(drop=True)], axis=1)
        fname = f"dataset_419_{SUFFIX[v]}"
        out.to_csv(OUT / f"{fname}.csv", index=False)
        out.to_parquet(OUT / f"{fname}.parquet", index=False)
        vinfo[v] = {"file_base": fname, "n_rows": len(out), "n_features": len(fcols), "feature_columns": fcols}

    an = pd.read_csv(SRC / "dataset_444_analytic_features.csv")
    an = an[~an["sample_id"].isin(ALL_EXCLUDED)].reset_index(drop=True)
    assert an["sample_id"].tolist() == keep["sample_id"].tolist()
    an["provenance_source"] = keep["provenance_source"].to_numpy()
    an["analysis_source"] = keep["analysis_source"].to_numpy()
    an["scope_domain"] = keep["scope_domain"].to_numpy()
    an["family_id"] = keep["family_id"].to_numpy()
    an["mechanism_id"] = keep["mechanism_id"].to_numpy()
    assert not an[ANALYTIC_FEATURE_COLUMNS].isna().any().any()
    an.to_csv(OUT / "dataset_419_analytic_features.csv", index=False)
    an.to_parquet(OUT / "dataset_419_analytic_features.parquet", index=False)

    # checks
    fam_counts = keep["family_id"].value_counts().to_dict()
    src_counts = keep.groupby("analysis_source")["label"].agg(n="size", n_leak="sum").reset_index()
    src_counts["n_benign"] = src_counts["n"] - src_counts["n_leak"]
    prov_counts = keep.groupby("provenance_source")["label"].agg(n="size", n_leak="sum").reset_index()
    prov_counts["n_benign"] = prov_counts["n"] - prov_counts["n_leak"]
    checks = {
        "n_rows": int(len(keep)),
        "n_benign": int((keep.label == 0).sum()),
        "n_leak": int((keep.label == 1).sum()),
        "removed_total": len(ALL_EXCLUDED),
        "removed_offheap_positive": len(EXCLUDE_OFFHEAP_LEAKS),
        "removed_offheap_benign": len(EXCLUDE_OFFHEAP_BENIGN),
        "removed_mixed_unconfirmed": len(EXCLUDE_MIXED_UNCONFIRMED),
        "excluded_ids": sorted(ALL_EXCLUDED),
        "provenance_counts": prov_counts.to_dict(orient="records"),
        "analysis_source_counts": src_counts.to_dict(orient="records"),
        "family_count": len(fam_counts),
        "family_sizes": fam_counts,
        "mechanism_count": mech_info["n_groups"],
        "mechanism_max_group": mech_info["max_group"],
        "mechanism_group_sizes": mech_info["sizes"],
        "scope_domain_counts": keep["scope_domain"].value_counts().to_dict(),
        "leak_scope_domain_counts": keep.loc[keep.label == 1, "scope_domain"].value_counts().to_dict(),
        "variants": vinfo,
        "n_points_total": int(keep.n_points.sum()),
        "analytic_no_nan": bool(not an[ANALYTIC_FEATURE_COLUMNS].isna().any().any()),
    }
    (OUT / "clean_419_dataset_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    (EXCL_OUT / "excluded_summary.json").write_text(json.dumps({
        "removed_total": len(ALL_EXCLUDED),
        "categories": {
            "offheap_native_leak": EXCLUDE_OFFHEAP_LEAKS,
            "offheap_benign": EXCLUDE_OFFHEAP_BENIGN,
            "mixed_or_unconfirmed_not_heap_metaspace": EXCLUDE_MIXED_UNCONFIRMED,
        },
        "LEAK_096_kept_note": "mixed metaspace+threads; ClassLoader/Metaspace verified by metaspace growth 14.4->38.7 MiB, G1 S=0.374, G3 ATTRIBUTED",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in checks.items() if k not in ("variants", "family_sizes", "mechanism_group_sizes", "excluded_ids")}, ensure_ascii=False, indent=2))
    print("top mechanism groups:", pd.Series(mech_info["sizes"]).sort_values(ascending=False).head(10).to_dict())


if __name__ == "__main__":
    main()
