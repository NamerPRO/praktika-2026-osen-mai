"""Classification metrics, grouped bootstrap confidence intervals, calibration."""
from __future__ import annotations

from typing import Callable, Iterable

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    roc_auc_score,
)


def binary_metrics(
    y_true: Iterable[int],
    y_prob: Iterable[float],
    threshold: float = 0.5,
) -> dict[str, float | int]:
    """Compute TPR, FPR, Precision, Recall, F1, Balanced Accuracy, PR-AUC, ROC-AUC."""
    y = np.asarray(list(y_true), dtype=int)
    p = np.asarray(list(y_prob), dtype=float)
    pred_1 = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred_1, labels=[0, 1]).ravel()
    tpr = tp / (tp + fn) if (tp + fn) > 0 else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) > 0 else float("nan")
    tnr = tn / (tn + fp) if (tn + fp) > 0 else float("nan")
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    f1 = (2 * prec * tpr / (prec + tpr)) if (prec + tpr) > 0 else 0.0
    bal_acc = 0.5 * (tpr + tnr) if np.isfinite(tpr) and np.isfinite(tnr) else float("nan")
    pr_auc = float(average_precision_score(y, p)) if len(set(y)) == 2 else float("nan")
    roc_auc = float(roc_auc_score(y, p)) if len(set(y)) == 2 else float("nan")
    brier = float(brier_score_loss(y, p)) if len(y) else float("nan")
    return {
        "threshold": float(threshold),
        "n": int(len(y)),
        "n_pos": int(y.sum()),
        "TP": int(tp),
        "FP": int(fp),
        "TN": int(tn),
        "FN": int(fn),
        "TPR": float(tpr),
        "Recall": float(tpr),
        "FPR": float(fpr),
        "TNR": float(tnr),
        "Precision": float(prec),
        "F1": float(f1),
        "BalancedAccuracy": float(bal_acc),
        "PR_AUC": float(pr_auc),
        "ROC_AUC": float(roc_auc),
        "Brier": float(brier),
        "Accuracy": float((tp + tn) / len(y)) if len(y) else float("nan"),
    }


def binary_metrics_from_pred(
    y_true: Iterable[int],
    y_pred: Iterable[int],
    y_prob: Iterable[float] | None = None,
) -> dict[str, float | int]:
    """Classification metrics from already-made binary decisions.

    AUC-like metrics are included only if ``y_prob`` is supplied.
    """
    y = np.asarray(list(y_true), dtype=int)
    pred = np.asarray(list(y_pred), dtype=int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    tpr = tp / (tp + fn) if (tp + fn) > 0 else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) > 0 else float("nan")
    tnr = tn / (tn + fp) if (tn + fp) > 0 else float("nan")
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    f1 = (2 * prec * tpr / (prec + tpr)) if (prec + tpr) > 0 else 0.0
    bal = 0.5 * (tpr + tnr) if np.isfinite(tpr) and np.isfinite(tnr) else float("nan")
    out: dict[str, float | int] = {
        "n": int(len(y)),
        "n_pos": int(y.sum()),
        "TP": int(tp),
        "FP": int(fp),
        "TN": int(tn),
        "FN": int(fn),
        "TPR": float(tpr),
        "Recall": float(tpr),
        "FPR": float(fpr),
        "TNR": float(tnr),
        "Precision": float(prec),
        "F1": float(f1),
        "BalancedAccuracy": float(bal),
        "Accuracy": float((tp + tn) / len(y)) if len(y) else float("nan"),
    }
    if y_prob is not None:
        p = np.asarray(list(y_prob), dtype=float)
        both = len(set(y.tolist())) == 2
        out["PR_AUC"] = float(average_precision_score(y, p)) if both else float("nan")
        out["ROC_AUC"] = float(roc_auc_score(y, p)) if both else float("nan")
        out["Brier"] = float(brier_score_loss(y, p)) if len(y) else float("nan")
    else:
        out["PR_AUC"] = float("nan")
        out["ROC_AUC"] = float("nan")
        out["Brier"] = float("nan")
    return out


def bootstrap_custom_ci(
    y_true: Iterable[int],
    groups: Iterable[object],
    metric_fn: Callable[[np.ndarray], dict[str, float]],
    *,
    n_boot: int = 1000,
    seed: int = 2026,
    sample_level: bool = False,
) -> dict[str, dict[str, float]]:
    """Stratified group-cluster bootstrap for arbitrary index-based metric_fn.

    ``metric_fn(idx)`` receives indices into the full arrays and returns a
    mapping metric_name -> value.  Point estimates are computed once on all
    indices; CIs are 2.5%/97.5% percentiles over bootstrap resamples.
    """
    y = np.asarray(list(y_true), dtype=int)
    g = np.asarray(list(groups), dtype=object)
    full = metric_fn(np.arange(len(y)))
    names = list(full.keys())
    base = {k: float(full[k]) for k in names}
    rng = np.random.default_rng(seed)
    samples: dict[str, list[float]] = {k: [] for k in names}
    for _ in range(n_boot):
        if sample_level:
            idx = []
            for cls in (0, 1):
                cls_idx = np.where(y == cls)[0]
                if len(cls_idx):
                    idx.append(rng.choice(cls_idx, size=len(cls_idx), replace=True))
            idx_arr = np.concatenate(idx)
        else:
            idx_arr = _stratified_group_bootstrap_indices(y, g, rng)
        if len(idx_arr) == 0 or len(np.unique(y[idx_arr])) < 2:
            continue
        m = metric_fn(idx_arr)
        for k in names:
            val = m.get(k, float("nan"))
            if val is not None and np.isfinite(val):
                samples[k].append(float(val))
    out: dict[str, dict[str, float]] = {}
    for k in names:
        arr = np.asarray(samples[k], dtype=float)
        if len(arr) == 0:
            out[k] = {"estimate": base[k], "ci_low": float("nan"), "ci_high": float("nan")}
        else:
            out[k] = {
                "estimate": base[k],
                "ci_low": float(np.quantile(arr, 0.025)),
                "ci_high": float(np.quantile(arr, 0.975)),
                "n_valid_boot": int(len(arr)),
            }
    return out


def _stratified_group_bootstrap_indices(
    y: np.ndarray,
    groups: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Resample groups with replacement separately inside each class stratum."""
    chosen: list[np.ndarray] = []
    for cls in (0, 1):
        cls_mask = y == cls
        cls_groups = np.unique(groups[cls_mask])
        if len(cls_groups) == 0:
            continue
        sampled = rng.choice(cls_groups, size=len(cls_groups), replace=True)
        for g in sampled:
            idx = np.where(cls_mask & (groups == g))[0]
            chosen.append(idx)
    if not chosen:
        return np.arange(len(y))
    return np.concatenate(chosen)


def bootstrap_metric_ci(
    y_true: Iterable[int],
    y_prob: Iterable[float],
    groups: Iterable[object],
    *,
    threshold: float = 0.5,
    metrics: list[str] | None = None,
    n_boot: int = 1000,
    seed: int = 2026,
    sample_level: bool = False,
) -> dict[str, dict[str, float]]:
    """95% percentile bootstrap CIs.

    By default uses stratified *group-cluster* bootstrap (resamples CV groups,
    preserving class strata), which respects dependency of windows in one
    scenario family.  ``sample_level=True`` resamples windows instead.
    """
    y = np.asarray(list(y_true), dtype=int)
    p = np.asarray(list(y_prob), dtype=float)
    g = np.asarray(list(groups), dtype=object)
    base = binary_metrics(y, p, threshold)
    wanted = metrics or ["TPR", "FPR", "Precision", "Recall", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
    rng = np.random.default_rng(seed)
    samples: dict[str, list[float]] = {m: [] for m in wanted}
    for _ in range(n_boot):
        if sample_level:
            idx = []
            for cls in (0, 1):
                cls_idx = np.where(y == cls)[0]
                if len(cls_idx):
                    idx.append(rng.choice(cls_idx, size=len(cls_idx), replace=True))
            idx_arr = np.concatenate(idx)
        else:
            idx_arr = _stratified_group_bootstrap_indices(y, g, rng)
        if len(np.unique(y[idx_arr])) < 2:
            continue
        m = binary_metrics(y[idx_arr], p[idx_arr], threshold)
        for name in wanted:
            val = m[name]
            if isinstance(val, (int, float)) and np.isfinite(val):
                samples[name].append(float(val))
    out: dict[str, dict[str, float]] = {}
    for name in wanted:
        arr = np.asarray(samples[name], dtype=float)
        if len(arr) == 0:
            out[name] = {"estimate": float(base[name]), "ci_low": float("nan"), "ci_high": float("nan")}
        else:
            out[name] = {
                "estimate": float(base[name]),
                "ci_low": float(np.quantile(arr, 0.025)),
                "ci_high": float(np.quantile(arr, 0.975)),
                "n_valid_boot": int(len(arr)),
            }
    return out


def expected_calibration_error(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = 5,
    strategy: str = "quantile",
) -> tuple[float, list[dict[str, float]]]:
    """ECE and reliability table for binary probabilities."""
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(y_prob, dtype=float)
    if strategy == "quantile":
        edges = np.unique(np.quantile(p, np.linspace(0, 1, n_bins + 1)))
        if len(edges) < 2:
            edges = np.array([0.0, 1.0])
    else:
        edges = np.linspace(0, 1, n_bins + 1)
    rows: list[dict[str, float]] = []
    ece = 0.0
    n = len(y)
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        if i == len(edges) - 2:
            mask = (p >= lo) & (p <= hi)
        else:
            mask = (p >= lo) & (p < hi)
        if not np.any(mask):
            continue
        conf = float(p[mask].mean())
        acc = float(y[mask].mean())
        frac = float(mask.sum() / n)
        ece += frac * abs(acc - conf)
        rows.append(
            {
                "bin_low": float(lo),
                "bin_high": float(hi),
                "n": int(mask.sum()),
                "mean_predicted": conf,
                "observed_positive_rate": acc,
                "gap": float(acc - conf),
            }
        )
    return float(ece), rows


def calibration_slope_intercept(y_true: np.ndarray, y_prob: np.ndarray) -> tuple[float, float]:
    """Descriptive logistic recalibration slope/intercept on logit(p)."""
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(y_prob, dtype=float), 1e-6, 1 - 1e-6)
    logit = np.log(p / (1 - p))
    X = np.column_stack([logit, np.ones_like(logit)])
    # Newton-Raphson for logistic regression (few iterations)
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = mu * (1 - mu)
        grad = X.T @ (y - mu)
        H = X.T @ (X * W[:, None]) + 1e-8 * np.eye(2)
        step = np.linalg.solve(H, grad)
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return float(beta[0]), float(beta[1])
