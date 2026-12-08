"""
ChurnSense AI — SHAP-Based Explainability Service

Produces human-readable explanations of individual predictions
using SHAP (SHapley Additive exPlanations).

Important disclaimer (displayed in UI):
"Explanations describe the model's behavior on this input.
They are not guaranteed causal explanations of why the customer
will or will not churn."
"""

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.core.logging import get_logger
from app.schemas.schemas import PredictionExplanationSchema, PredictionFactorSchema

logger = get_logger(__name__)

try:
    import shap
    _SHAP_AVAILABLE = True
except ImportError:
    _SHAP_AVAILABLE = False
    logger.warning("SHAP not available — falling back to feature importance explanations")


class ExplainabilityService:
    """
    Generates SHAP-based explanations for individual customer predictions.

    Strategy:
        - TreeExplainer for tree-based models (RF, GB, XGBoost) — efficient
        - LinearExplainer for Logistic Regression
        - KernelExplainer as universal fallback (slower, use for small inputs)
    """

    def explain(
        self,
        model: Any,
        X_instance: np.ndarray,
        feature_names: List[str],
        background_data: Optional[np.ndarray] = None,
        display_values: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Compute SHAP values for a single prediction instance.

        Parameters:
            model:          Fitted sklearn/XGBoost estimator
            X_instance:     Shape (1, n_features) — the single input to explain
            feature_names:  Names corresponding to columns in X_instance
            background_data: Optional sample of training data for explainers
            display_values: Optional unscaled/original feature values keyed by feature name

        Returns:
            dict with shap_values, top_risk_factors, top_protective_factors, base_value
        """
        if not _SHAP_AVAILABLE:
            return self._feature_importance_fallback(
                model, X_instance, feature_names, display_values=display_values
            )

        try:
            return self._shap_explain(
                model, X_instance, feature_names, background_data, display_values=display_values
            )
        except Exception as e:
            logger.warning("SHAP explanation failed (%s), using fallback", str(e))
            return self._feature_importance_fallback(
                model, X_instance, feature_names, display_values=display_values
            )

    def _shap_explain(
        self,
        model: Any,
        X_instance: np.ndarray,
        feature_names: List[str],
        background_data: Optional[np.ndarray],
        display_values: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """SHAP-based explanation for a supported model type using real training background."""
        model_type = type(model).__name__.lower()
        bg_sample = background_data[:100] if background_data is not None and len(background_data) > 0 else None

        if any(t in model_type for t in ("forest", "tree", "gradient", "xgb")):
            if bg_sample is not None:
                try:
                    explainer = shap.TreeExplainer(model, data=bg_sample)
                except Exception:
                    explainer = shap.TreeExplainer(model)
            else:
                explainer = shap.TreeExplainer(model)

            shap_values = explainer.shap_values(X_instance)
            exp_vals = np.asarray(explainer.expected_value).reshape(-1)
            base_value = float(exp_vals[1] if len(exp_vals) > 1 else exp_vals[0])

            # For binary classifiers, TreeExplainer returns 3D array (1, n_features, 2) or list [class0, class1]
            if isinstance(shap_values, np.ndarray) and shap_values.ndim == 3 and shap_values.shape[2] == 2:
                sv = shap_values[0, :, 1]
            elif isinstance(shap_values, list) and len(shap_values) == 2:
                sv = shap_values[1][0]
            else:
                sv = shap_values[0] if shap_values.ndim > 1 else shap_values

        elif "logistic" in model_type or "linear" in model_type:
            if bg_sample is None:
                logger.warning("LinearExplainer requires training background_data; using fallback")
                return self._feature_importance_fallback(
                    model, X_instance, feature_names, display_values=display_values
                )
            bg = shap.maskers.Independent(bg_sample)
            explainer = shap.LinearExplainer(model, masker=bg)
            shap_values = explainer.shap_values(X_instance)
            exp_vals = np.asarray(explainer.expected_value).reshape(-1)
            base_value = float(exp_vals[0])
            sv = shap_values[0] if shap_values.ndim > 1 else shap_values

        else:
            if bg_sample is None:
                logger.warning("KernelExplainer requires training background_data; using fallback")
                return self._feature_importance_fallback(
                    model, X_instance, feature_names, display_values=display_values
                )
            explainer = shap.KernelExplainer(model.predict_proba, bg_sample[:50])
            shap_values = explainer.shap_values(X_instance, nsamples=100)
            exp_vals = np.asarray(explainer.expected_value).reshape(-1)
            base_value = float(exp_vals[1] if len(exp_vals) > 1 else exp_vals[0])
            sv = shap_values[1][0] if isinstance(shap_values, list) else shap_values[0]

        return self._build_explanation(
            sv,
            X_instance[0],
            feature_names,
            base_value,
            method="shap",
            display_values=display_values,
        )

    def _feature_importance_fallback(
        self,
        model: Any,
        X_instance: np.ndarray,
        feature_names: List[str],
        display_values: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        When SHAP is unavailable, use feature importances as a coarse approximation.
        These are model-global importances multiplied by feature value signs,
        NOT SHAP values, and should be labeled accordingly.
        """
        if hasattr(model, "feature_importances_"):
            fi = model.feature_importances_
        elif hasattr(model, "coef_"):
            fi = np.abs(model.coef_[0])
        else:
            fi = np.ones(X_instance.shape[1])

        instance_vals = X_instance[0]
        approx_sv = fi * np.sign(instance_vals - instance_vals.mean())
        return self._build_explanation(
            approx_sv,
            instance_vals,
            feature_names,
            base_value=0.0,
            method="feature_importance",
            display_values=display_values,
        )

    def _build_explanation(
        self,
        shap_values: np.ndarray,
        feature_values: np.ndarray,
        feature_names: List[str],
        base_value: float,
        method: str = "shap",
        display_values: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Format SHAP values into risk/protective factor lists using original display values."""
        min_len = min(len(shap_values), len(feature_values), len(feature_names))
        sv = shap_values[:min_len]
        fv = feature_values[:min_len]
        fn = feature_names[:min_len]

        shap_dict = {
            fn[i]: (float(sv[i]) if math.isfinite(float(sv[i])) else 0.0)
            for i in range(min_len)
        }

        # Sort by absolute SHAP value
        sorted_items = sorted(shap_dict.items(), key=lambda x: abs(x[1]), reverse=True)

        risk_factors: List[PredictionFactorSchema] = []
        protective_factors: List[PredictionFactorSchema] = []

        for feat, sv_val in sorted_items[:12]:
            idx = fn.index(feat) if feat in fn else 0
            if display_values and feat in display_values:
                disp = display_values[feat]
                if isinstance(disp, dict):
                    shown_value: Any = disp.get("actual")
                    description = _human_readable_description(feat, disp, sv_val)
                else:
                    num = float(disp)
                    shown_value = int(num) if num.is_integer() else round(num, 4)
                    description = _human_readable_description(feat, shown_value, sv_val)
            else:
                raw_num = float(fv[idx]) if idx < len(fv) else 0.0
                shown_value = round(raw_num if math.isfinite(raw_num) else 0.0, 4)
                description = _human_readable_description(feat, shown_value, sv_val)

            direction = "positive" if sv_val > 0 else "negative"
            factor = PredictionFactorSchema(
                feature=feat,
                value=shown_value,
                shap_value=round(sv_val, 6),
                direction=direction,
                description=description,
            )

            if sv_val > 0:
                risk_factors.append(factor)
            else:
                protective_factors.append(factor)

        safe_base = float(base_value) if math.isfinite(float(base_value)) else 0.0
        return {
            "shap_values": shap_dict,
            "top_risk_factors": [f.model_dump() for f in risk_factors[:5]],
            "top_protective_factors": [f.model_dump() for f in protective_factors[:5]],
            "base_value": round(safe_base, 6),
            "explanation_method": method,
        }


def _human_readable_description(feature: str, value: Any, shap_value: float) -> str:
    """Generate a brief human-readable description of a feature contribution."""
    direction_word = "increases" if shap_value > 0 else "decreases"

    if isinstance(value, dict) and "column" in value:
        col = value["column"]
        cat = value["category"]
        actual = value["actual"]
        if value.get("is_match"):
            return f"{col}: {actual} — {direction_word} churn probability"
        return f"{col}: {actual} (not {cat}) — {direction_word} churn probability"

    num = float(value)
    norm_key = feature.lower().replace("_", "")
    if norm_key == "ismonthtomonth":
        base = "Month-to-month contract" if num >= 0.5 else "Non-month-to-month contract"
    elif norm_key == "hastechsupport":
        base = "Has tech support: Yes" if num >= 0.5 else "Has tech support: No"
    elif norm_key in ("isseniorcitizen", "seniorcitizen"):
        base = "Senior citizen: Yes" if num >= 0.5 else "Senior citizen: No"
    elif norm_key == "tenure":
        base = f"Customer tenure: {num:.0f} months"
    elif norm_key == "monthlycharges":
        base = f"Monthly charges: ₹{num:.2f}"
    elif norm_key == "totalcharges":
        base = f"Total lifetime charges: ₹{num:.2f}"
    elif norm_key == "servicecount":
        base = f"Number of subscribed services: {num:.0f}"
    elif norm_key == "monthlytototalratio":
        base = f"Monthly-to-total charge ratio: {num:.3f}"
    elif norm_key == "chargepertenuremonth":
        base = f"Average monthly spend: ₹{num:.2f}"
    else:
        base = f"{feature}: {num:g}" if num.is_integer() else f"{feature}: {num:.3f}"
    return f"{base} — {direction_word} churn probability"
