# -*- coding: utf-8 -*-
"""LOADPROOF V3 abstention wrapper for one frozen model at a time.

Output always follows the approved JSON schema:
  - status "predict": content = {verdict, probability, threshold}
  - status "abstain": content = {code, reason}
  - diagnostics = {model, input_health, [model_probability only for abstain]}

No g1_status in input_health, no cross-model probabilities or agreement.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier


class LoadProofAbstentionPredictor:
    def __init__(
        self,
        package_dir: str | Path | None = None,
        policy_path: str | Path | None = None,
        model_id: str = "LOADPROOF_V3__catboost",
    ):
        if package_dir is None:
            package_dir = Path(__file__).resolve().parents[1]
        self.package_dir = Path(package_dir)
        if policy_path is None:
            policy_path = self.package_dir / "config" / "abstention_loadproof_v3_20261223.json"
        self.policy_path = Path(policy_path)
        self.policy = json.loads(self.policy_path.read_text(encoding="utf-8"))
        self.model_id = model_id
        self.threshold = float(self.policy.get("threshold", 0.5))
        self.selected_features = list(self.policy["selected_features"])
        self.meta = json.loads(
            (self.package_dir / "models" / "loadproof_v3_20261223" / "model_metadata.json").read_text(encoding="utf-8")
        )
        if model_id not in self.meta:
            raise KeyError(f"Unknown model_id: {model_id}")
        self.model_meta = self.meta[model_id]
        if self.model_meta["feature_columns"] != self.selected_features:
            raise ValueError("Policy selected_features do not match frozen model feature_columns")
        model_path = self.package_dir / self.model_meta["model_path"]
        if self.model_meta["model_kind"] == "catboost":
            model = CatBoostClassifier()
            model.load_model(str(model_path))
        else:
            model = joblib.load(model_path)
        self.model = model
        self.nan_fraction_max = float(self.policy["nan_fraction_max"])
        self.batch_constant_fraction_max = float(self.policy["batch_constant_fraction_max"])
        self.min_batch_size = int(self.policy["min_batch_size_for_batch_gate"])
        self.critical_missing_features = list(self.policy["critical_missing_features"])
        margin_map = self.policy["margin_min_by_model"]
        kind = str(self.model_meta.get("model_kind", ""))
        if model_id in margin_map:
            self.margin_min = float(margin_map[model_id])
        elif kind in margin_map:
            self.margin_min = float(margin_map[kind])
        else:
            raise KeyError(f"No margin_min for {model_id}/{kind} in policy")
        self.schema_version = str(self.policy.get("schema_version", "1.0"))

    def _prepare(self, X: pd.DataFrame) -> pd.DataFrame:
        if isinstance(X, pd.Series):
            X = X.to_frame().T
        missing = [c for c in self.selected_features if c not in X.columns]
        if missing:
            raise ValueError(f"Missing selected features: {missing[:10]}")
        Xs = X[self.selected_features].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        return Xs

    @staticmethod
    def _finite_count_and_missing(Xs: pd.DataFrame) -> pd.DataFrame:
        finite = np.isfinite(Xs.to_numpy(dtype=float))
        out = pd.DataFrame(index=Xs.index)
        out["finite_features"] = finite.sum(axis=1).astype(int)
        out["nan_fraction"] = 1.0 - finite.mean(axis=1)
        out["missing_feature_blocks"] = [
            [c for c, ok in zip(Xs.columns, row) if not ok] for row in finite
        ]
        return out

    @staticmethod
    def _batch_health(Xs: pd.DataFrame, min_batch_size: int) -> dict[str, Any]:
        n = len(Xs)
        if n < min_batch_size:
            return {
                "batch_size": int(n),
                "constant_feature_count": None,
                "batch_constant_feature_fraction": None,
            }
        # nunique(dropna=True) <= 1 includes finite constants and all-NaN columns.
        constant_mask = Xs.nunique(dropna=True) <= 1
        const_count = int(constant_mask.sum())
        frac = float(const_count / len(Xs.columns))
        return {
            "batch_size": int(n),
            "constant_feature_count": const_count,
            "batch_constant_feature_fraction": frac,
        }

    def _build_result(
        self,
        sample_id: str | None,
        prob: float,
        row_health: dict[str, Any],
        batch_health: dict[str, Any],
    ) -> dict[str, Any]:
        input_health = {
            "finite_features": int(row_health["finite_features"]),
            "nan_fraction": round(float(row_health["nan_fraction"]), 6),
            "batch_size": int(batch_health["batch_size"]),
            "constant_feature_count": batch_health["constant_feature_count"],
            "batch_constant_feature_fraction": (
                None
                if batch_health["batch_constant_feature_fraction"] is None
                else round(float(batch_health["batch_constant_feature_fraction"]), 6)
            ),
            "missing_feature_blocks": list(row_health["missing_feature_blocks"]),
        }

        batch_degenerate = (
            batch_health["batch_constant_feature_fraction"] is not None
            and batch_health["batch_constant_feature_fraction"] >= self.batch_constant_fraction_max
            and batch_health["batch_size"] >= self.min_batch_size
        )
        critical_missing = all(
            f in row_health["missing_feature_blocks"] for f in self.critical_missing_features
        )

        code = None
        reason = None
        if float(row_health["nan_fraction"]) > self.nan_fraction_max:
            code = "INSUFFICIENT_DATA"
            reason = (
                f"Недостаточно данных: доля NaN среди {len(self.selected_features)} признаков "
                f"{float(row_health['nan_fraction']):.4f} превышает порог {self.nan_fraction_max:.4f}."
            )
        elif batch_degenerate:
            code = "DEGENERATE_FEATURES"
            reason = (
                f"Вырожденный вход: {batch_health['constant_feature_count']} из "
                f"{len(self.selected_features)} признаков константны или полностью NaN на батче "
                f"({float(batch_health['batch_constant_feature_fraction']):.4f} при пороге "
                f"{self.batch_constant_fraction_max:.2f}); недостаточно информации для решения."
            )
        elif critical_missing:
            code = "INSUFFICIENT_DATA"
            reason = (
                "Недостаточно данных: отсутствуют критические признаки "
                + ", ".join(self.critical_missing_features)
                + "."
            )
        elif not math.isfinite(prob):
            code = "INSUFFICIENT_DATA"
            reason = "Модель вернула нечисловую вероятность."
        elif abs(prob - self.threshold) < self.margin_min:
            code = "LOW_CONFIDENCE"
            reason = (
                f"Неуверенное предсказание: |p - {self.threshold:.1f}| = "
                f"{abs(prob - self.threshold):.4f} меньше порога уверенности {self.margin_min:.4f}."
            )

        if code is None:
            verdict = "leak" if prob >= self.threshold else "benign"
            content = {
                "verdict": verdict,
                "probability": float(prob),
                "threshold": float(self.threshold),
            }
            status = "predict"
            diagnostics = {"model": self.model_id, "input_health": input_health}
        else:
            content = {"code": code, "reason": reason}
            status = "abstain"
            diagnostics = {
                "model": self.model_id,
                "model_probability": float(prob) if math.isfinite(prob) else None,
                "input_health": input_health,
            }

        doc: dict[str, Any] = {"schema_version": self.schema_version, "status": status}
        if sample_id is not None:
            doc["sample_id"] = str(sample_id)
        doc["content"] = content
        doc["diagnostics"] = diagnostics
        return doc

    def predict_one(self, row: pd.Series | dict[str, Any], sample_id: str | None = None) -> dict[str, Any]:
        """Score one scenario without batch-level degeneracy statistics."""
        if isinstance(row, dict):
            row = pd.Series(row)
        Xs = self._prepare(row.to_frame().T)
        Xs.index = [0]
        prob = float(np.asarray(self.model.predict_proba(Xs)[:, 1], dtype=float)[0])
        rh = self._finite_count_and_missing(Xs).iloc[0].to_dict()
        bh = self._batch_health(Xs, min_batch_size=self.min_batch_size)
        return self._build_result(sample_id, prob, rh, bh)

    def predict_batch(self, X: pd.DataFrame, sample_ids: list[Any] | None = None) -> list[dict[str, Any]]:
        """Score a batch; batch-level feature degeneracy is evaluated across rows."""
        Xs = self._prepare(X)
        if sample_ids is None:
            sample_ids = list(X.index.astype(str))
        if len(sample_ids) != len(Xs):
            raise ValueError("sample_ids length mismatch")
        probs = np.asarray(self.model.predict_proba(Xs)[:, 1], dtype=float)
        row_health = self._finite_count_and_missing(Xs)
        bh = self._batch_health(Xs, min_batch_size=self.min_batch_size)
        results = []
        for i in range(len(Xs)):
            rh = row_health.iloc[i].to_dict()
            results.append(self._build_result(str(sample_ids[i]), float(probs[i]), rh, bh))
        return results

    def predict_to_jsonl(self, X: pd.DataFrame, out_path: str | Path, sample_ids: list[Any] | None = None) -> list[dict[str, Any]]:
        results = self.predict_batch(X, sample_ids=sample_ids)
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=False) for r in results) + "\n", encoding="utf-8")
        return results
