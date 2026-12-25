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
old_l = list(csv.DictReader(open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8")))
heap = {"heap_retention", "unbounded_growth", "input_driven", "pressure_dependent_retention"}
old_l = [r for r in old_l if r["scenario_class"] in heap]
new_rows = json.loads((ROOT / "newtests/RESULTS-newtests_full.json").read_text(encoding="utf-8"))["rows"]
new_b = [r for r in new_rows if r.get("class", "").startswith("benign")]
new_l = [r for r in new_rows if not r.get("class", "").startswith("benign")]

try:
    font_manager.findfont("Times New Roman", fallback_to_default=False)
    plt.rcParams["font.family"] = "Times New Roman"
except Exception:
    plt.rcParams["font.family"] = "DejaVu Serif"
plt.rcParams["font.size"] = 12

rnd = random.Random(7)
fig, ax = plt.subplots(figsize=(13, 6.5), dpi=180)
obx = [r["v10a_S_ref"] for r in old_b]
oly = [0.27 + rnd.uniform(-0.06, 0.06) for _ in obx]
olx = [float(r["S_ref"]) for r in old_l]
oly2 = [0.73 + rnd.uniform(-0.06, 0.06) for _ in olx]
nbx = [r["S_ref"] for r in new_b]
nby = [0.10 + rnd.uniform(-0.035, 0.035) for _ in nbx]
nlx = [r["S_ref"] for r in new_l]
nly = [0.90 + rnd.uniform(-0.035, 0.035) for _ in nlx]

ax.scatter(obx, oly, s=38, color="#2E75B6", alpha=0.70, edgecolor="white", linewidth=0.4,
           label=f"old benign (n={len(obx)})")
ax.scatter(olx, oly2, s=38, color="#C00000", alpha=0.70, edgecolor="white", linewidth=0.4,
           label=f"old heap-leak (n={len(olx)})")
ax.scatter(nbx, nby, s=95, color="#7030A0", marker="s", alpha=0.95, edgecolor="white",
           linewidth=0.7, zorder=5, label=f"new benign (n={len(nbx)})")
ax.scatter(nlx, nly, s=105, color="#ED7D31", marker="^", alpha=0.98, edgecolor="white",
           linewidth=0.7, zorder=5, label=f"new leak (n={len(nlx)})")

ax.axvline(0.26, color="black", linewidth=2.2)
ax.axvline(0.339, color="#7F6000", linewidth=1.1, linestyle=":")
ax.axvline(0.70, color="gray", linewidth=1.1, linestyle="--")
ax.text(0.28, 0.50,
        "0.26 = cluster boundary\n"
        "old tests: FP 2/100, heap 50/57\n"
        "new tests: TP 4/5, FP 1/5, TN 4/5, FN 1/5\n"
        "new FN: NT_LEAK_SLOW (0.204)\n"
        "new FP: NT_BENIGN_FILL (0.797)",
        ha="left", va="center", fontsize=11, bbox=dict(boxstyle="round,pad=0.4",
        facecolor="white", edgecolor="#BFBFBF", alpha=0.92))
ax.text(0.339, -0.001, "K-means 0.339", ha="center", va="bottom", fontsize=9,
        color="#7F6000", rotation=90)
ax.text(0.70, 0.001, "old 0.70", ha="center", va="bottom", fontsize=9,
        color="gray", rotation=90)

ax.set_xlim(-0.78, 0.92)
ax.set_ylim(-0.02, 1.10)
ax.set_xlabel("S_ref — нормированная выраженность роста")
ax.set_ylabel("old (верх/низ) и new (края)  (jitter)")
ax.set_yticks([])
ax.set_title("Benign и heap-утечки: старые + новые тесты")
ax.legend(loc="upper left", frameon=False, fontsize=10)
ax.grid(axis="x", alpha=0.2)

fig.tight_layout()
out = ROOT / "reports/v10/THRESHOLD-CLOUD-NEWTESTS.png"
fig.savefig(out)
print(out)
print("old", len(old_b), len(old_l), "new", len(new_b), len(new_l))
