"""
ChurnSense AI — Model Training Pipeline

Trains multiple ML models on a prepared dataset using leakage-free
Stratified K-Fold cross-validation inside the training split and a
strictly held-out stratified test set.

Models implemented:
    1. Logistic Regression
    2. Decision Tree
    3. Random Forest
    4. Gradient Boosting (sklearn)
    5. XGBoost

Evaluation metrics:
    ROC-AUC, PR-AUC (Average Precision), Precision, Recall, F1, Accuracy,
    and confusion matrix. Model selection during benchmarking uses CV metrics
    only — never the held-out test set.
"""

import hashlib
import json
import math
import os
import platform
import random
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import imblearn
import joblib
import numpy as np
import pandas as pd
import sklearn
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline as SklearnPipeline
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight

from app.core.config import get_settings
from app.core.logging import get_logger
from app.ml.preprocessing.preprocessor import ChurnPreprocessor

logger = get_logger(__name__)
settings = get_settings()

try:
    import xgboost as xgb
    from xgboost import XGBClassifier
    _XGBOOST_AVAILABLE = True
except Exception:  # Catches ImportError AND dylib loading errors on macOS without libomp
    xgb = None  # type: ignore[assignment]
    _XGBOOST_AVAILABLE = False
    logger.warning("XGBoost not available (missing libomp or not installed) — will be skipped if requested")

try:
    import shap as _shap_pkg
    _SHAP_VERSION: Optional[str] = getattr(_shap_pkg, "__version__", None)
except Exception:
    _SHAP_VERSION = None


def _set_global_seeds(seed: int) -> None:
    """Set deterministic seeds for Python and NumPy RNGs."""
    random.seed(seed)
    np.random.seed(seed)


def _compute_file_sha256(file_path: str) -> str:
    """Compute SHA-256 hex digest of a file for dataset lineage tracking."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _collect_library_versions() -> Dict[str, Optional[str]]:
    """Collect exact runtime library versions stored in model metadata."""
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__,
        "joblib": joblib.__version__,
        "imbalanced_learn": imblearn.__version__,
        "xgboost": getattr(xgb, "__version__", None) if _XGBOOST_AVAILABLE else None,
        "shap": _SHAP_VERSION,
    }


def _to_json_safe(obj: Any) -> Any:
    """Recursively convert numpy/non-JSON types (and NaN/Inf floats) for strict JSON storage."""
    if isinstance(obj, dict):
        return {str(k): _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_json_safe(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        val = float(obj)
        return val if math.isfinite(val) else None
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, np.ndarray):
        return _to_json_safe(obj.tolist())
    return obj


# ── Model Registry ──────────────────────────────────────────────────────────

def _build_model(
    algorithm: str,
    random_state: int = 42,
    handle_imbalance: str = "class_weight",
    scale_pos_weight: float = 1.0,
) -> Any:
    """
    Factory for creating an untrained model instance with explicit seed and
    class imbalance configuration.
    """
    cw = "balanced" if handle_imbalance == "class_weight" else None
    spw = scale_pos_weight if handle_imbalance == "class_weight" else 1.0

    registry = {
        "logistic_regression": lambda: LogisticRegression(
            max_iter=1000,
            class_weight=cw,
            solver="lbfgs",
            random_state=random_state,
        ),
        "decision_tree": lambda: DecisionTreeClassifier(
            max_depth=10,
            class_weight=cw,
            random_state=random_state,
        ),
        "random_forest": lambda: RandomForestClassifier(
            n_estimators=100,
            class_weight=cw,
            max_depth=15,
            n_jobs=-1,
            random_state=random_state,
        ),
        "gradient_boosting": lambda: GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=5,
            random_state=random_state,
        ),
    }
    if _XGBOOST_AVAILABLE:
        registry["xgboost"] = lambda: XGBClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=5,
            scale_pos_weight=spw,
            eval_metric="logloss",
            random_state=random_state,
        )

    if algorithm not in registry:
        raise ValueError(
            f"Unknown algorithm '{algorithm}'. "
            f"Supported: {list(registry.keys())}"
        )
    return registry[algorithm]()


def _build_pipeline(
    algorithm: str,
    preprocessing_config: Dict[str, Any],
    random_state: int,
    y_train_fold: np.ndarray,
) -> Any:
    """
    Build a complete end-to-end Pipeline(preprocessor -> [SMOTE] -> classifier)
    so every fold fits preprocessing and resampling strictly on its training data.
    """
    handle_imbalance = preprocessing_config.get("handle_imbalance", "class_weight")
    if handle_imbalance not in ("none", "smote", "class_weight"):
        raise ValueError(f"Unsupported handle_imbalance option: '{handle_imbalance}'")

    pos_count = int(np.sum(y_train_fold == 1))
    neg_count = int(np.sum(y_train_fold == 0))
    scale_pos_weight = float(neg_count / max(pos_count, 1))

    preprocessor = ChurnPreprocessor(config=preprocessing_config)
    estimator = _build_model(
        algorithm=algorithm,
        random_state=random_state,
        handle_imbalance=handle_imbalance,
        scale_pos_weight=scale_pos_weight,
    )

    if handle_imbalance == "smote":
        min_class = min(pos_count, neg_count)
        if min_class >= 2:
            k_neighbors = min(5, min_class - 1)
            return ImbPipeline([
                ("preprocessor", preprocessor),
                ("smote", SMOTE(random_state=random_state, k_neighbors=k_neighbors)),
                ("classifier", estimator),
            ])
        logger.warning(
            "Skipping SMOTE for this fold: minority class has only %d sample(s)", min_class
        )

    return SklearnPipeline([
        ("preprocessor", preprocessor),
        ("classifier", estimator),
    ])


def _fit_pipeline(
    pipeline: Any,
    X_df: pd.DataFrame,
    y: np.ndarray,
    algorithm: str,
    handle_imbalance: str,
) -> Any:
    """Fit a pipeline, passing balanced sample_weight for GradientBoosting when requested."""
    if algorithm == "gradient_boosting" and handle_imbalance == "class_weight":
        sample_weight = compute_sample_weight(class_weight="balanced", y=y)
        pipeline.fit(X_df, y, classifier__sample_weight=sample_weight)
    else:
        pipeline.fit(X_df, y)
    return pipeline


# ── Metrics Computation ─────────────────────────────────────────────────────

def compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: Optional[np.ndarray],
    feature_names: List[str],
    model: Any,
    split: str = "test",
) -> Dict[str, Any]:
    """Compute ROC-AUC, PR-AUC, Precision, Recall, F1, Accuracy, and confusion matrix."""
    acc = round(float(accuracy_score(y_true, y_pred)), 4)
    prec = round(float(precision_score(y_true, y_pred, zero_division=0)), 4)
    rec = round(float(recall_score(y_true, y_pred, zero_division=0)), 4)
    f1 = round(float(f1_score(y_true, y_pred, zero_division=0)), 4)
    cm = confusion_matrix(y_true, y_pred).tolist()

    roc_auc = None
    pr_auc = None
    if y_prob is not None and len(np.unique(y_true)) > 1:
        try:
            roc_auc = round(float(roc_auc_score(y_true, y_prob)), 4)
            pr_auc = round(float(average_precision_score(y_true, y_prob)), 4)
        except Exception:
            pass

    feature_importances: Optional[Dict[str, float]] = None
    if hasattr(model, "feature_importances_") and feature_names:
        fi = model.feature_importances_
        sorted_pairs = sorted(zip(feature_names, fi), key=lambda x: x[1], reverse=True)
        feature_importances = {k: round(float(v), 6) for k, v in sorted_pairs[:20]}

    return {
        "split": split,
        "accuracy": acc,
        "precision": prec,
        "recall": rec,
        "f1_score": f1,
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "confusion_matrix": cm,
        "feature_importances": feature_importances,
    }


def _aggregate_cv_metrics(fold_metrics: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """Aggregate per-fold metrics into mean CV metrics and standard deviations."""
    keys = ("accuracy", "precision", "recall", "f1_score", "roc_auc", "pr_auc")
    means: Dict[str, Any] = {"split": "cv", "confusion_matrix": None, "feature_importances": None}
    stds: Dict[str, float] = {}
    for k in keys:
        vals = [m[k] for m in fold_metrics if m.get(k) is not None]
        if vals:
            means[k] = round(float(np.mean(vals)), 4)
            stds[f"{k}_std"] = round(float(np.std(vals)), 4)
        else:
            means[k] = None
    return means, stds


# ── Training Pipeline ───────────────────────────────────────────────────────

class ModelTrainer:
    """
    Orchestrates leakage-free end-to-end model training and benchmarking.

    Steps:
        1. Load dataset CSV and compute SHA-256 hash
        2. Hold out a stratified test set BEFORE any preprocessing or CV
        3. Run Stratified K-Fold CV on training split with preprocessing inside each fold
        4. Fit final preprocessing + model pipeline on full training split
        5. Evaluate on held-out test set
        6. Save bundled pipeline + preprocessor + SHAP background + metadata
    """

    def train(
        self,
        csv_path: str,
        target_col: str,
        algorithm: str,
        test_split: float = 0.2,
        random_state: int = 42,
        preprocessing_config: Optional[Dict[str, Any]] = None,
        output_dir: str = "./ml/models",
        cv_folds: int = 5,
    ) -> Dict[str, Any]:
        """Train a single model with stratified CV + held-out test evaluation."""
        _set_global_seeds(random_state)
        df = pd.read_csv(csv_path, low_memory=False)
        if target_col not in df.columns:
            raise ValueError(
                f"Target column '{target_col}' not found in dataset. "
                f"Available columns: {list(df.columns)}"
            )

        dataset_sha256 = _compute_file_sha256(csv_path)
        X_df = df.drop(columns=[target_col])
        y = ChurnPreprocessor.encode_target_series(df[target_col])
        if len(np.unique(y)) < 2:
            raise ValueError("Target column must have at least 2 distinct classes for classification")

        X_train_df, X_test_df, y_train, y_test = train_test_split(
            X_df,
            y,
            test_size=test_split,
            random_state=random_state,
            stratify=y,
        )

        return self._train_on_split(
            X_train_df=X_train_df,
            X_test_df=X_test_df,
            y_train=y_train,
            y_test=y_test,
            algorithm=algorithm,
            test_split=test_split,
            random_state=random_state,
            preprocessing_config=preprocessing_config,
            output_dir=output_dir,
            cv_folds=cv_folds,
            dataset_sha256=dataset_sha256,
            total_rows=len(df),
        )

    def benchmark(
        self,
        csv_path: str,
        target_col: str,
        algorithms: Optional[List[str]] = None,
        test_split: float = 0.2,
        random_state: int = 42,
        preprocessing_config: Optional[Dict[str, Any]] = None,
        output_dir: str = "./ml/models",
        cv_folds: int = 5,
        selection_metric: str = "roc_auc",
    ) -> Dict[str, Any]:
        """
        Train and compare multiple algorithms on an identical stratified split,
        selecting the winning algorithm strictly by cross-validation performance.
        """
        _set_global_seeds(random_state)
        df = pd.read_csv(csv_path, low_memory=False)
        if target_col not in df.columns:
            raise ValueError(
                f"Target column '{target_col}' not found in dataset. "
                f"Available columns: {list(df.columns)}"
            )

        dataset_sha256 = _compute_file_sha256(csv_path)
        X_df = df.drop(columns=[target_col])
        y = ChurnPreprocessor.encode_target_series(df[target_col])
        if len(np.unique(y)) < 2:
            raise ValueError("Target column must have at least 2 distinct classes for classification")

        X_train_df, X_test_df, y_train, y_test = train_test_split(
            X_df,
            y,
            test_size=test_split,
            random_state=random_state,
            stratify=y,
        )

        algos = algorithms or [
            "logistic_regression",
            "decision_tree",
            "random_forest",
            "gradient_boosting",
            "xgboost",
        ]

        results: Dict[str, Dict[str, Any]] = {}
        failures: Dict[str, str] = {}
        for algo in algos:
            try:
                results[algo] = self._train_on_split(
                    X_train_df=X_train_df,
                    X_test_df=X_test_df,
                    y_train=y_train,
                    y_test=y_test,
                    algorithm=algo,
                    test_split=test_split,
                    random_state=random_state,
                    preprocessing_config=preprocessing_config,
                    output_dir=output_dir,
                    cv_folds=cv_folds,
                    dataset_sha256=dataset_sha256,
                    total_rows=len(df),
                )
            except Exception as exc:
                logger.error("Benchmark algorithm %s failed: %s", algo, str(exc))
                failures[algo] = str(exc)

        if not results:
            raise RuntimeError(f"All benchmark algorithms failed: {failures}")

        def _cv_selection_key(item: Tuple[str, Dict[str, Any]]) -> Tuple[float, float, float]:
            cv_m = item[1]["cv_metrics"]
            primary = cv_m.get(selection_metric) or 0.0
            pr_auc = cv_m.get("pr_auc") or 0.0
            f1 = cv_m.get("f1_score") or 0.0
            return (float(primary), float(pr_auc), float(f1))

        selected_algo, selected_result = max(results.items(), key=_cv_selection_key)
        return {
            "selected_algorithm": selected_algo,
            "selection_basis": f"cv.{selection_metric} (never held-out test set)",
            "selected_model_id": selected_result["model_id"],
            "results": results,
            "failures": failures,
        }

    def _train_on_split(
        self,
        X_train_df: pd.DataFrame,
        X_test_df: pd.DataFrame,
        y_train: np.ndarray,
        y_test: np.ndarray,
        algorithm: str,
        test_split: float,
        random_state: int,
        preprocessing_config: Optional[Dict[str, Any]],
        output_dir: str,
        cv_folds: int,
        dataset_sha256: str,
        total_rows: int,
    ) -> Dict[str, Any]:
        start = time.time()
        _set_global_seeds(random_state)
        cfg = dict(preprocessing_config or {})
        cfg.setdefault("scale_numeric", "standard")
        cfg.setdefault("handle_imbalance", "class_weight")
        handle_imbalance = cfg["handle_imbalance"]

        logger.info(
            "Starting training: algorithm=%s, seed=%d, cv_folds=%d, imbalance=%s",
            algorithm, random_state, cv_folds, handle_imbalance,
        )

        # 1. Stratified K-Fold CV strictly inside training split
        min_class_count = int(np.bincount(y_train).min())
        effective_folds = min(cv_folds, min_class_count)
        if effective_folds < 2:
            raise ValueError(
                f"Insufficient minority-class samples ({min_class_count}) for stratified CV"
            )

        skf = StratifiedKFold(n_splits=effective_folds, shuffle=True, random_state=random_state)
        fold_metrics: List[Dict[str, Any]] = []

        for fold_idx, (tr_idx, val_idx) in enumerate(skf.split(X_train_df, y_train), start=1):
            X_tr_fold = X_train_df.iloc[tr_idx]
            y_tr_fold = y_train[tr_idx]
            X_val_fold = X_train_df.iloc[val_idx]
            y_val_fold = y_train[val_idx]

            fold_pipeline = _build_pipeline(algorithm, cfg, random_state, y_tr_fold)
            _fit_pipeline(fold_pipeline, X_tr_fold, y_tr_fold, algorithm, handle_imbalance)

            y_val_pred = fold_pipeline.predict(X_val_fold)
            y_val_prob = (
                fold_pipeline.predict_proba(X_val_fold)[:, 1]
                if hasattr(fold_pipeline, "predict_proba") else None
            )
            fold_m = compute_metrics(
                y_val_fold, y_val_pred, y_val_prob, feature_names=[], model=None, split=f"cv_fold_{fold_idx}"
            )
            fold_metrics.append(fold_m)

        cv_metrics, cv_std = _aggregate_cv_metrics(fold_metrics)

        # 2. Fit final pipeline on full training split
        final_pipeline = _build_pipeline(algorithm, cfg, random_state, y_train)
        _fit_pipeline(final_pipeline, X_train_df, y_train, algorithm, handle_imbalance)

        fitted_preprocessor: ChurnPreprocessor = final_pipeline.named_steps["preprocessor"]
        fitted_model = final_pipeline.named_steps["classifier"]
        feature_names = fitted_preprocessor.feature_names_out

        # Deterministic background data from transformed training split for SHAP
        X_train_transformed = fitted_preprocessor.transform(X_train_df)
        rng = np.random.default_rng(random_state)
        bg_size = min(100, X_train_transformed.shape[0])
        bg_indices = rng.choice(X_train_transformed.shape[0], size=bg_size, replace=False)
        background_data = X_train_transformed[bg_indices]

        # 3. Evaluate on training split and untouched held-out test split
        y_train_pred = final_pipeline.predict(X_train_df)
        y_test_pred = final_pipeline.predict(X_test_df)
        y_train_prob = (
            final_pipeline.predict_proba(X_train_df)[:, 1]
            if hasattr(final_pipeline, "predict_proba") else None
        )
        y_test_prob = (
            final_pipeline.predict_proba(X_test_df)[:, 1]
            if hasattr(final_pipeline, "predict_proba") else None
        )

        train_metrics = compute_metrics(
            y_train, y_train_pred, y_train_prob, feature_names, fitted_model, "train"
        )
        test_metrics = compute_metrics(
            y_test, y_test_pred, y_test_prob, feature_names, fitted_model, "test"
        )

        logger.info(
            "CV (%d-fold) — roc_auc=%s, pr_auc=%s, f1=%s | Held-out test — roc_auc=%s, pr_auc=%s, f1=%s",
            effective_folds,
            cv_metrics["roc_auc"], cv_metrics["pr_auc"], cv_metrics["f1_score"],
            test_metrics["roc_auc"], test_metrics["pr_auc"], test_metrics["f1_score"],
        )

        # 4. Persist bundled preprocessing + model + metadata
        os.makedirs(output_dir, exist_ok=True)
        model_id = str(uuid.uuid4())
        artifact_path = os.path.join(output_dir, f"model_{model_id}.joblib")
        metadata_path = os.path.join(output_dir, f"metadata_{model_id}.json")

        hyperparameters = _to_json_safe(fitted_model.get_params())
        metadata = _to_json_safe({
            "model_id": model_id,
            "algorithm": algorithm,
            "parameters": hyperparameters,
            "preprocessing_config": cfg,
            "cv_folds": effective_folds,
            "cv_std": cv_std,
            "metrics": {
                "cv": cv_metrics,
                "train": train_metrics,
                "test": test_metrics,
            },
            "feature_names": feature_names,
            "library_versions": _collect_library_versions(),
            "seed": random_state,
            "test_split": test_split,
            "dataset_sha256": dataset_sha256,
            "dataset_rows": total_rows,
            "train_rows": len(X_train_df),
            "test_rows": len(X_test_df),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

        bundle = {
            "pipeline": final_pipeline,
            "preprocessor": fitted_preprocessor,
            "model": fitted_model,
            "background_data": background_data,
            "metadata": metadata,
        }
        joblib.dump(bundle, artifact_path)
        with open(metadata_path, "w", encoding="utf-8") as mf:
            json.dump(metadata, mf, indent=2)

        elapsed = round(time.time() - start, 2)
        logger.info("Training complete in %.2fs. Bundle saved to %s", elapsed, artifact_path)

        return {
            "model_id": model_id,
            "algorithm": algorithm,
            "artifact_path": artifact_path,
            "preprocessor_path": artifact_path,
            "metadata_path": metadata_path,
            "metadata": metadata,
            "feature_names": feature_names,
            "hyperparameters": hyperparameters,
            "cv_metrics": cv_metrics,
            "cv_std": cv_std,
            "metrics": [cv_metrics, train_metrics, test_metrics],
            "training_time_seconds": elapsed,
        }
