# -*- coding: utf-8 -*-
"""Cloud plot with all datasets and controlling-stake results at threshold 0.26."""
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\PeterA\AppData\Local\Temp\opencode\pydeps")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
old_b = json.loads((ROOT / "reports/v10/BENIGN-VALIDATION.json").read_text(encoding="utf-8"))["rows"]
old_l_all = list(csv.DictReader(open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8")))
heap = {"heap_retention", "unbounded_growth", "input_driven",
        "pressure_dependent_retention"}
old_l = [r for r in old_l_all if r["scenario_class"] in heap]
new_rows = json.loads((ROOT / "newtests/RESULTS-newtests_full.json").read_text(encoding="utf-8"))["rows"]
new_b = [r for r in new_rows if r.get("class", "").startswith("benign")]
new_l = [r for r in new_rows if not r.get("class", "").startswith("benign")]
cs = json.loads((ROOT / "controlling-stake/RESULTS-controlling-stake.json").read_text(encoding="utf-8"))["rows"]
cs_b = [r for r in cs if r["type"] == "benign"]
cs_l = [r for r in cs if r["type"] == "leak"]

try:
    font_manager.findfont("Times New Roman", fallback_to_default=False)
    plt.rcParams["font.family"] = "Times New Roman"
except Exception:
    plt.rcParams["font.family"] = "DejaVu Serif"
plt.rcParams["font.size"] = 12

rnd = random.Random(20261216)
fig, ax = plt.subplots(figsize=(13, 7.0), dpi=180)

lanes = [
    (old_l, 0.92, "#C00000", "o", 36, 0.65, "old heap-leak (n=57)", "white"),
    (new_l, 0.79, "#ED7D31", "^", 70, 0.95, "NEWTESTS leak (n=5)", "white"),
    (cs_l, 0.66, "#AD1457", "X", 64, 0.85, "controlling-stake leak (n=25)", "white"),
    (cs_b, 0.34, "#1B5E20", "D", 58, 0.85, "controlling-stake benign (n=25)", "white"),
    (new_b, 0.21, "#7030A0", "s", 70, 0.95, "NEWTESTS benign (n=5)", "white"),
    (old_b, 0.08, "#2E75B6", "o", 34, 0.65, "old benign (n=100)", "white"),
]

for data, y0, color, marker, size, alpha, label, edge in lanes:
    if label.startswith("old"):
        xs = [r["v10a_S_ref"] if "v10a_S_ref" in r else float(r["S_ref"]) for r in data]
    elif label.startswith("NEWTESTS"):
        xs = [r.get("S_ref", r.get("v10a_S_ref")) for r in data]
    else:
        xs = [r["S_ref_measured"] for r in data]
    xs = [float(x) for x in xs]
    ys = [y0 + rnd.uniform(-0.032, 0.032) for _ in xs]
    z = 6 if label.startswith("controlling") else 4
    ax.scatter(xs, ys, s=size, color=color, marker=marker, alpha=alpha,
               edgecolor=edge, linewidth=0.5, zorder=z, label=label)

ax.axvline(0.26, color="black", linewidth=2.2, zorder=2)
ax.axvline(0.339, color="#7F6000", linewidth=1.1, linestyle=":", zorder=1)
ax.axvline(0.70, color="gray", linewidth=1.1, linestyle="--", zorder=1)
ax.text(0.26, 1.01, "0.26", ha="center", va="bottom", fontsize=10, fontweight="bold")
ax.text(0.339, 1.01, "0.339", ha="center", va="bottom", fontsize=9, color="#7F6000")
ax.text(0.70, 1.01, "0.70", ha="center", va="bottom", fontsize=9, color="gray")

ax.text(-0.75, 0.50,
        "Порог 0.26:\n"
        "old: benign FP 2/100; heap 50/57\n"
        "NEWTESTS: TP4 FP1 TN4 FN1\n"
        "controlling-stake: TP21 FP19 TN6 FN4\n"
        "TPR 0.84; FPR 0.76; accuracy 0.54",
        ha="left", va="center", fontsize=10,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                  edgecolor="#BFBFBF", alpha=0.95))

ax.set_xlim(-0.78, 0.96)
ax.set_ylim(-0.02, 1.09)
ax.set_xlabel("S_ref — нормированная выраженность роста")
ax.set_ylabel("группы (jitter)")
ax.set_yticks([])
ax.set_title("Benign и heap-leak: все точки и порог 0.26", pad=14)
ax.legend(loc="upper left", ncol=2, frameon=False, fontsize=8.5,
          handletextpad=0.3, columnspacing=0.8)
ax.grid(axis="x", alpha=0.2)

fig.tight_layout()
out = ROOT / "reports/v10/THRESHOLD-CLOUD-CONTROLLING-STAKE.png"
fig.savefig(out)
print(out)
print("counts", len(old_b), len(old_l), len(new_b), len(new_l), len(cs_b), len(cs_l))
