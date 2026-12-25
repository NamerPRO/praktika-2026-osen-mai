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
benign = json.loads((ROOT / "reports/v10/BENIGN-VALIDATION.json").read_text(encoding="utf-8"))["rows"]
leaks = list(csv.DictReader(open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8")))
heap = {"heap_retention", "unbounded_growth", "input_driven", "pressure_dependent_retention"}
leaks = [r for r in leaks if r["scenario_class"] in heap]
leaks_eligible = [r for r in leaks if float(r["tObs"]) >= 1200
                  and r["exposure_status"] == "VALID" and r["g1_status"] == "VALID"]
leaks_marginal = [r for r in leaks if r not in leaks_eligible]

try:
    font_manager.findfont("Times New Roman", fallback_to_default=False)
    plt.rcParams["font.family"] = "Times New Roman"
except Exception:
    plt.rcParams["font.family"] = "DejaVu Serif"
plt.rcParams["font.size"] = 12

rnd = random.Random(42)
fig, ax = plt.subplots(figsize=(13, 6.5), dpi=180)
bx = [r["v10a_S_ref"] for r in benign]
by = [0.15 + rnd.uniform(-0.07, 0.07) for _ in bx]
lx = [float(r["S_ref"]) for r in leaks_eligible]
ly = [0.85 + rnd.uniform(-0.07, 0.07) for _ in lx]
mx = [float(r["S_ref"]) for r in leaks_marginal]
my = [0.85 + rnd.uniform(-0.03, 0.03) for _ in mx]

ax.scatter(bx, by, s=42, color="#2E75B6", alpha=0.72, edgecolor="white", linewidth=0.5,
           label=f"benign (n={len(bx)})")
ax.scatter(lx, ly, s=42, color="#C00000", alpha=0.72, edgecolor="white", linewidth=0.5,
           label=f"leak, heap-eligible (n={len(lx)})")
ax.scatter(mx, my, s=42, facecolors="none", edgecolors="#C00000", linewidth=1.1,
           label=f"heap, exposure<1200 (n={len(mx)})")

ax.axvline(0.26, color="black", linewidth=2.2)
ax.axvline(0.339, color="#7F6000", linewidth=1.2, linestyle=":")
ax.axvline(0.70, color="gray", linewidth=1.2, linestyle="--")
ax.text(0.26, 1.02, "0.26", ha="center", va="bottom", fontsize=10, fontweight="bold")
ax.text(0.339, 1.02, "0.339", ha="center", va="bottom", fontsize=9, color="#7F6000")
ax.text(0.70, 1.02, "0.70", ha="center", va="bottom", fontsize=9, color="gray")

ax.text(0.30, 0.50,
        "0.26 — граница GMM/KDE\n"
        "benign FP 2/100; heap 50/57\n"
        "K-means 0.339: heap 46/57\n"
        "0.70 (старый ручной): heap 23/57",
        ha="left", va="center", fontsize=11,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                  edgecolor="#BFBFBF", alpha=0.94))

ax.annotate("BENIGN_012 (FP)", (0.8206, 0.15), xytext=(0.76, 0.01),
            ha="center", va="bottom", fontsize=9, color="#2E75B6",
            arrowprops=dict(arrowstyle="-", color="#2E75B6", lw=0.6))
ax.annotate("BENIGN_039", (-0.6935, 0.15), xytext=(-0.66, 0.01),
            ha="center", va="bottom", fontsize=9, color="#2E75B6",
            arrowprops=dict(arrowstyle="-", color="#2E75B6", lw=0.6))

ax.set_xlim(-0.78, 0.92)
ax.set_ylim(-0.04, 1.12)
ax.set_xlabel("S_ref — нормированная выраженность роста")
ax.set_yticks([])
ax.set_ylabel("benign / leak (jitter)")
ax.set_title("Разделение benign и heap-утечек по S_ref", pad=14)
ax.legend(loc="upper left", frameon=False, fontsize=10)
ax.grid(axis="x", alpha=0.2)

fig.tight_layout()
out = ROOT / "reports/v10/THRESHOLD-CLOUD.png"
fig.savefig(out)
print(out)
print("benign", len(bx), "leak", len(lx))
