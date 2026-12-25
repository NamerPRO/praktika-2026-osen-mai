"""Recompile and verify all labeled Proof Java programs against synthetic true trajectories."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    manifest = pd.read_csv(ROOT / "data" / "synthetic" / "synthetic_manifest.csv")
    series = pd.read_csv(ROOT / "data" / "synthetic" / "synthetic_series.csv")
    classes = HERE / "classes"
    classes.mkdir(exist_ok=True)
    stems = manifest["file_stem"].tolist() if "file_stem" in manifest.columns else manifest["sample_id"].tolist()
    sources = HERE / "sources.txt"
    sources.write_text("\n".join(f"java/{stem}.java" for stem in stems), encoding="utf-8")
    r = subprocess.run(
        ["javac", "-encoding", "UTF-8", "-d", "classes", "@sources.txt"],
        cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode != 0:
        print("javac failed:", r.stderr[:2000])
        sys.exit(1)
    true_by = {sid: df.sort_values("point_index")["heap_true_mib"].tolist() for sid, df in series.groupby("sample_id", sort=False)}
    rows = []
    mby = manifest.set_index("sample_id")
    for sid, stem in zip(manifest["sample_id"].tolist(), stems):
        rr = subprocess.run(["java", "-cp", "classes", stem], cwd=HERE, capture_output=True, text=True, timeout=30)
        got = []
        if rr.returncode == 0:
            for line in rr.stdout.strip().splitlines():
                parts = line.split()
                if len(parts) == 2:
                    got.append(round(float(parts[1]), 3))
        exp = [round(float(v), 3) for v in true_by[sid]]
        ok = rr.returncode == 0 and len(got) == len(exp) and all(abs(a - b) < 1e-9 for a, b in zip(got, exp))
        rows.append({
            "sample_id": sid, "file_stem": stem, "label_name": mby.loc[sid, "label_name"],
            "family": mby.loc[sid, "family"], "exit_code": rr.returncode,
            "n_printed": len(got), "n_expected": len(exp), "verified": ok,
        })
    res = pd.DataFrame(rows)
    res.to_csv(HERE / "proof_verification_results_rerun.csv", index=False)
    print(f"compiled javac rc=0, verified {int(res.verified.sum())}/{len(res)}")
    if not res.verified.all():
        print(res[~res.verified].to_string(index=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
