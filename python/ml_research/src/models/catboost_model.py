"""Conservative CatBoost / Random Forest models and leakage-safe CV helpers."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold

# Conservative starting configuration for a small corpus (~160 windows, 30 leaks)
CONSERVATIVE_CATBOOST_PARAMS: dict[str, object] = {
    "iterations": 300,
    "depth": 2,
    "learning_rate": 0.05,
    "l2_leaf_reg": 6.0,
    "loss_function": "Logloss",
    "eval_metric": "AUC",
    "bootstrap_type": "Bayesian",
    "bagging_temperature": 1.0,
    "random_seed": 42,
    "thread_count": 1,
    "allow_writing_files": False,
    "verbose": False,
    "boosting_type": "Plain",
}


def make_catboost(seed: int = 42, **overrides: object) -> CatBoostClassifier:
    params = dict(CONSERVATIVE_CATBOOST_PARAMS)
    params["random_seed"] = seed
    params.update(overrides)
    return CatBoostClassifier(**params)


def make_random_forest(seed: int = 42, **overrides: object) -> RandomForestClassifier:
    params: dict[str, object] = {
        "n_estimators": 400,
        "max_depth": 4,
        "min_samples_leaf": 2,
        "class_weight": "balanced_subsample",
        "random_state": seed,
        "n_jobs": 1,
    }
    params.update(overrides)
    return RandomForestClassifier(**params)


def _inner_group_validation_split(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Pick a group-disjoint inner validation split that has both classes."""
    try:
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
        for tr_idx, va_idx in sgkf.split(X_train, y_train, groups_train):
            if len(np.unique(y_train[tr_idx])) == 2 and len(np.unique(y_train[va_idx])) == 2:
                return tr_idx, va_idx
    except Exception:
        pass
    splitter = GroupShuffleSplit(n_splits=20, test_size=0.2, random_state=seed)
    for tr_idx, va_idx in splitter.split(X_train, y_train, groups_train):
        if len(np.unique(y_train[tr_idx])) == 2 and len(np.unique(y_train[va_idx])) == 2:
            return tr_idx, va_idx
    raise RuntimeError("Could not build a class-balanced group-disjoint inner validation split")


@dataclass
class FoldFitInfo:
    best_iteration: int
    n_inner_train: int
    n_inner_val: int
    early_stopping_used: bool


def fit_catboost_grouped_early_stopping(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    X_test: pd.DataFrame,
    *,
    seed: int,
    fold: int,
    params_overrides: dict[str, object] | None = None,
) -> tuple[np.ndarray, FoldFitInfo]:
    """Fit CatBoost with group-disjoint inner validation and outer-test prediction.

    Early stopping uses ONLY an inner group-disjoint validation subset of the
    outer training data.  The outer test fold is never seen during training or
    early stopping.  After selecting best_iteration on inner validation, the
    model is refitted on the full outer training set with that number of
    iterations.
    """
    y_train = np.asarray(y_train, dtype=int)
    tr_idx, va_idx = _inner_group_validation_split(X_train, y_train, np.asarray(groups_train), seed + fold)
    overrides = dict(params_overrides or {})
    model_inner = make_catboost(
        seed=seed + fold,
        iterations=int(overrides.pop("iterations", CONSERVATIVE_CATBOOST_PARAMS["iterations"])),
        early_stopping_rounds=40,
        **overrides,
    )
    model_inner.fit(
        X_train.iloc[tr_idx],
        y_train[tr_idx],
        eval_set=(X_train.iloc[va_idx], y_train[va_idx]),
        verbose=False,
    )
    best_iter = int(model_inner.get_best_iteration() or 0)
    if best_iter <= 0:
        best_iter = int(CONSERVATIVE_CATBOOST_PARAMS["iterations"])
    best_iter = max(20, min(best_iter, int(CONSERVATIVE_CATBOOST_PARAMS["iterations"])))
    final_params = dict(params_overrides or {})
    final_params["iterations"] = best_iter
    final_params.pop("early_stopping_rounds", None)
    model_final = make_catboost(seed=seed + fold, **final_params)
    model_final.fit(X_train, y_train, verbose=False)
    proba = model_final.predict_proba(X_test)[:, 1]
    info = FoldFitInfo(
        best_iteration=best_iter,
        n_inner_train=int(len(tr_idx)),
        n_inner_val=int(len(va_idx)),
        early_stopping_used=True,
    )
    return np.asarray(proba, dtype=float), info
