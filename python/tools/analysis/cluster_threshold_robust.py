import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\PeterA\AppData\Local\Temp\opencode\pydeps")
import numpy as np
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
benign = json.loads((ROOT / "reports/v10/BENIGN-VALIDATION.json").read_text(encoding="utf-8"))["rows"]
leaks = list(csv.DictReader(open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8")))
heap = {"heap_retention", "unbounded_growth", "input_driven", "pressure_dependent_retention"}
leak = [r for r in leaks if r["scenario_class"] in heap]
xb = np.array([r["v10a_S_ref"] for r in benign], dtype=float)
xl = np.array([float(r["S_ref"]) for r in leak])
elig = np.array([float(r["tObs"]) >= 1200 and r["exposure_status"] == "VALID"
                 and r["g1_status"] == "VALID" for r in leak])
x = np.concatenate([xb, xl])
y = np.concatenate([np.zeros(len(xb)), np.ones(len(xl))])


def metrics(t, gated=True):
    pred = (x >= t).astype(int)
    if gated:
        pred[len(xb):] = pred[len(xb):] & elig.astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tpr = tp / (tp + fn) if tp + fn else float("nan")
    fpr = fp / (fp + tn) if fp + tn else float("nan")
    return {"t": float(t), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "tpr": tpr, "fpr": fpr, "balanced_acc": 0.5 * (tpr + 1 - fpr),
            "youden": tpr - fpr}


def kmeans_t(data):
    km = KMeans(n_clusters=2, random_state=0, n_init=50).fit(data.reshape(-1, 1))
    c = np.sort(km.cluster_centers_.ravel())
    return float((c[0] + c[1]) / 2)


def gmm_t(data):
    gm = GaussianMixture(n_components=2, random_state=0, n_init=10).fit(data.reshape(-1, 1))
    means = gm.means_.ravel()
    order = np.argsort(means)
    grid = np.linspace(data.min() - 0.01, data.max() + 0.01, 100001)
    p = gm.predict_proba(grid.reshape(-1, 1))[:, order[1]]
    idx = np.where(np.diff((p >= 0.5).astype(int)) != 0)[0]
    return float(grid[idx[0]]) if len(idx) else float((means[order[0]] + means[order[1]]) / 2)


tkm = kmeans_t(x)
tgm = gmm_t(x)
# Otsu
xs = np.sort(x)
best_t, best_b = None, -1
for i in range(1, len(xs)):
    t = (xs[i - 1] + xs[i]) / 2
    a, b = x[x < t], x[x >= t]
    if len(a) == 0 or len(b) == 0:
        continue
    between = (len(a) / len(x)) * (len(b) / len(x)) * (a.mean() - b.mean()) ** 2
    if between > best_b:
        best_b, best_t = between, t
totsu = float(best_t)
# bootstrap (stratified resampling, preserving class counts)
rng = np.random.default_rng(0)
bkm, bgm = [], []
for _ in range(300):
    idx = np.concatenate([rng.choice(len(xb), len(xb), replace=True),
                          len(xb) + rng.choice(len(xl), len(xl), replace=True)])
    data = x[idx]
    try:
        bkm.append(kmeans_t(data))
    except Exception:
        pass
    try:
        bgm.append(gmm_t(data))
    except Exception:
        pass
res = {
    "n_benign": len(xb), "n_leak": len(xl), "eligible_leaks": int(elig.sum()),
    "kmeans": {"threshold": tkm, "metrics_gated": metrics(tkm),
               "metrics_raw": metrics(tkm, False),
               "bootstrap_2.5": float(np.quantile(bkm, .025)),
               "bootstrap_97.5": float(np.quantile(bkm, .975))},
    "gmm": {"threshold": tgm, "metrics_gated": metrics(tgm),
            "metrics_raw": metrics(tgm, False),
            "bootstrap_2.5": float(np.quantile(bgm, .025)),
            "bootstrap_97.5": float(np.quantile(bgm, .975))},
    "otsu": {"threshold": totsu, "metrics_gated": metrics(totsu),
             "metrics_raw": metrics(totsu, False)},
    "at_0.60": {"metrics_gated": metrics(.60), "metrics_raw": metrics(.60, False)},
    "at_0.70": {"metrics_gated": metrics(.70), "metrics_raw": metrics(.70, False)},
}
(ROOT / "reports/v10/CLUSTER-THRESHOLD.json").write_text(
    json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=2, ensure_ascii=False))
