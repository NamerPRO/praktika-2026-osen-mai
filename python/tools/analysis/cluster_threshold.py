import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\PeterA\AppData\Local\Temp\opencode\pydeps")
import numpy as np
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.mixture import GaussianMixture

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
benign = json.loads((ROOT / "reports/v10/BENIGN-VALIDATION.json").read_text(encoding="utf-8"))["rows"]
leaks = list(csv.DictReader(open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8")))
heap = {"heap_retention", "unbounded_growth", "input_driven", "pressure_dependent_retention"}
leak = [r for r in leaks if r["scenario_class"] in heap]
x_ben = np.array([r["v10a_S_ref"] for r in benign], dtype=float)
x_leak = np.array([float(r["S_ref"]) for r in leak], dtype=float)
x = np.concatenate([x_ben, x_leak])
y = np.concatenate([np.zeros(len(x_ben)), np.ones(len(x_leak))])


def metrics(t):
    pred = (x >= t).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tpr = tp / (tp + fn) if tp + fn else float("nan")
    fpr = fp / (fp + tn) if fp + tn else float("nan")
    bal = 0.5 * (tpr + 1 - fpr)
    youden = tpr - fpr
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else float("nan")
    return {"t": float(t), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "tpr": tpr, "fpr": fpr, "balanced_acc": bal, "youden": youden, "f1": f1}


def kmeans_boundary():
    km = KMeans(n_clusters=2, random_state=0, n_init=50).fit(x.reshape(-1, 1))
    c = np.sort(km.cluster_centers_.ravel())
    # Decision boundary: midpoint between centroids; nearest-centroid rule.
    return float((c[0] + c[1]) / 2), c.tolist(), km.labels_


def gmm_boundary():
    gm = GaussianMixture(n_components=2, random_state=0, n_init=10).fit(x.reshape(-1, 1))
    means = gm.means_.ravel()
    order = np.argsort(means)
    grid = np.linspace(x.min() - 0.01, x.max() + 0.01, 200001)
    # probability of the high-mean component
    hi = order[1]
    p = gm.predict_proba(grid.reshape(-1, 1))[:, hi]
    # crossing 0.5
    idx = np.where(np.diff((p >= 0.5).astype(int)) != 0)[0]
    t = float(grid[idx[0]]) if len(idx) else float((means[order[0]] + means[order[1]]) / 2)
    return t, means.tolist(), gm


def otsu():
    xs = np.sort(x)
    best_t, best_b = None, -1
    for i in range(1, len(xs)):
        t = (xs[i - 1] + xs[i]) / 2
        a = x[x < t]
        b = x[x >= t]
        if len(a) == 0 or len(b) == 0:
            continue
        w0, w1 = len(a) / len(x), len(b) / len(x)
        between = w0 * w1 * (a.mean() - b.mean()) ** 2
        if between > best_b:
            best_b, best_t = between, t
    return float(best_t)


def ward_boundary():
    ac = AgglomerativeClustering(n_clusters=2, linkage="ward").fit(x.reshape(-1, 1))
    lab = ac.labels_
    lo, hi = x[lab == 0], x[lab == 1]
    if len(lo) == 0 or len(hi) == 0:
        return float("nan")
    # boundary between closest points of different clusters
    return float((lo.max() + hi.min()) / 2) if lo.max() < hi.min() else float("nan")


def gap_boundaries():
    # all midpoints between sorted adjacent points that separate a low/high cluster
    xs = np.sort(np.unique(x))
    return [(xs[i] + xs[i + 1]) / 2 for i in range(len(xs) - 1)]


res = {}
for name, fn in [("kmeans", kmeans_boundary), ("gmm", gmm_boundary),
                 ("otsu", otsu), ("ward", ward_boundary)]:
    t, info, extra = (None, None, None)
    if fn is kmeans_boundary:
        t, info, extra = fn()
    elif fn is gmm_boundary:
        t, info, extra = fn()
    else:
        t = fn()
    res[name] = {"threshold": t, "center_info": info, "metrics": metrics(t)}

# Best threshold under several label-aware criteria for comparison.
grid = np.linspace(max(0.0, x.min()), x.max(), 20001)
ms = [metrics(t) for t in grid]
res["oracle"] = {
    "best_balanced": max(ms, key=lambda m: m["balanced_acc"]),
    "best_youden": max(ms, key=lambda m: m["youden"]),
    "best_f1": max(ms, key=lambda m: m["f1"]),
    "at_0.60": metrics(0.60),
    "at_0.70": metrics(0.70),
}

# kmeans cluster composition
tkm = res["kmeans"]["threshold"]
km = KMeans(n_clusters=2, random_state=0, n_init=50).fit(x.reshape(-1, 1))
centers = np.sort(km.cluster_centers_.ravel())
# infer low/high by centroid
low = x[km.labels_ == np.argmin(km.cluster_centers_.ravel())]
high = x[km.labels_ == np.argmax(km.cluster_centers_.ravel())]
res["kmeans"]["centers"] = centers.tolist()
res["kmeans"]["low_n"] = len(low); res["kmeans"]["high_n"] = len(high)
res["kmeans"]["low_benign"] = int((low <= max(x_ben)).sum())  # rough
res["kmeans"]["high_leak"] = int((high >= min(x_leak)).sum())
(ROOT / "reports/v10/CLUSTER-THRESHOLD.json").write_text(
    json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=2, ensure_ascii=False))
