"""
ChurnSense AI — Preprocessing Pipeline

Builds a reusable sklearn Pipeline/ColumnTransformer that:
1. Drops identifier columns to prevent memorization/leakage
2. Applies deterministic feature engineering
3. Imputes missing values using training-fold statistics
4. Encodes categorical features and scales numeric features

Critical design rule: The pipeline is fitted strictly on training data
(and inside each CV fold) and serialized together with the model so
training and inference apply identical transformations.
"""

from typing import Any, Dict, List, Optional, Tuple, Union

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, StandardScaler

from app.core.logging import get_logger
from app.ml.features.feature_engineer import ChurnFeatureEngineer

logger = get_logger(__name__)

_IDENTIFIER_COLUMNS = {"customerid", "customer_id", "id"}
_TARGET_STRING_MAP = {
    "yes": 1,
    "no": 0,
    "true": 1,
    "false": 0,
    "1": 1,
    "0": 0,
    "churn": 1,
    "retained": 0,
}


class ChurnPreprocessor(BaseEstimator, TransformerMixin):
    """
    Encapsulates the data preprocessing pipeline for churn prediction.

    Supports both:
      1. Direct DataFrame + target usage:
         `X_train, y_train = preprocessor.fit_transform(df_train, target_col="Churn")`
         `X_test = preprocessor.transform(df_test)`
      2. scikit-learn / imblearn Pipeline usage:
         `Pipeline([("preprocessor", ChurnPreprocessor(config=...)), ("classifier", clf)])`
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config
        self.feature_engineer = ChurnFeatureEngineer()
        self.column_transformer: Optional[ColumnTransformer] = None
        self.numeric_features: List[str] = []
        self.categorical_features: List[str] = []
        self.raw_input_columns_: List[str] = []
        self.feature_names_out: List[str] = []
        self._is_fitted = False

    @staticmethod
    def encode_target_series(y_raw: pd.Series) -> np.ndarray:
        """Encode a binary target Series to integer 0/1 numpy array."""
        if pd.api.types.is_bool_dtype(y_raw):
            return y_raw.astype(int).to_numpy()
        if pd.api.types.is_numeric_dtype(y_raw):
            numeric = pd.to_numeric(y_raw, errors="coerce")
            if numeric.isna().any():
                raise ValueError("Target column contains missing or non-numeric values")
            return numeric.astype(int).to_numpy()

        lowered = y_raw.astype(str).str.strip().str.lower()
        mapped = lowered.map(_TARGET_STRING_MAP)
        if mapped.isna().any():
            numeric = pd.to_numeric(y_raw, errors="coerce")
            mapped = mapped.fillna(numeric)
        if mapped.isna().any():
            bad_vals = sorted(set(y_raw[mapped.isna()].astype(str).tolist()))[:5]
            raise ValueError(f"Unrecognized target values: {bad_vals}")
        return mapped.astype(int).to_numpy()

    @staticmethod
    def _drop_identifier_columns(df: pd.DataFrame) -> pd.DataFrame:
        """Drop row-identifier columns that must never be used as model features."""
        drop_cols = [c for c in df.columns if c.lower().strip() in _IDENTIFIER_COLUMNS]
        return df.drop(columns=drop_cols) if drop_cols else df.copy()

    def fit(self, X: pd.DataFrame, y: Optional[Any] = None) -> "ChurnPreprocessor":
        """Fit feature engineering and ColumnTransformer strictly on training data X."""
        df = self._drop_identifier_columns(X)
        self.raw_input_columns_ = list(df.columns)
        self.feature_engineer = ChurnFeatureEngineer()
        df_fe = self.feature_engineer.fit_transform(df)

        self._identify_columns(df_fe)
        df_aligned = self._align_types_preserving_missing(df_fe)

        self.column_transformer = self._build_column_transformer()
        self.column_transformer.fit(df_aligned)
        self.feature_names_out = self._get_feature_names()
        self._is_fitted = True

        logger.info(
            "Preprocessor fitted: %d numeric, %d categorical features → %d output features",
            len(self.numeric_features), len(self.categorical_features), len(self.feature_names_out),
        )
        return self

    def fit_transform(
        self, df: pd.DataFrame, y: Optional[Any] = None, target_col: Optional[str] = None
    ) -> Union[np.ndarray, Tuple[np.ndarray, np.ndarray]]:
        """
        Fit on training data and transform it.

        Supports both `fit_transform(df, "Churn")` / `fit_transform(df, target_col="Churn")`
        returning `(X, y)`, and standard sklearn `fit_transform(X, y)` returning `X`.
        """
        if target_col is None and isinstance(y, str):
            target_col = y
            y = None

        if target_col is not None:
            if target_col not in df.columns:
                raise ValueError(
                    f"Target column '{target_col}' not found in dataset. "
                    f"Available columns: {list(df.columns)}"
                )
            df_features = df.copy()
            y_raw = df_features.pop(target_col)
            y_encoded = self.encode_target_series(y_raw)
            if len(np.unique(y_encoded)) < 2:
                raise ValueError(
                    "Target column must have at least 2 distinct classes for classification"
                )
            self.fit(df_features, y_encoded)
            X_transformed = self.transform(df_features)
            return X_transformed, y_encoded

        self.fit(df, y)
        return self.transform(df)

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        """Apply the fitted preprocessing pipeline without overwriting NaNs before imputation."""
        if not self._is_fitted or self.column_transformer is None:
            raise RuntimeError("Preprocessor must be fitted before calling transform()")

        df_clean = self._drop_identifier_columns(df)
        df_clean = self._normalize_input_columns(df_clean)
        df_fe = self.feature_engineer.transform(df_clean)
        df_aligned = self._align_types_preserving_missing(df_fe)
        return self.column_transformer.transform(df_aligned)

    def get_display_feature_values(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Return original (unscaled, pre-OHE) feature values mapped to each output
        feature name in `feature_names_out` for human-readable SHAP explanations.
        """
        if not self._is_fitted or self.column_transformer is None or len(df) == 0:
            return {}

        df_clean = self._drop_identifier_columns(df)
        df_clean = self._normalize_input_columns(df_clean)
        df_fe = self.feature_engineer.transform(df_clean)
        df_aligned = self._align_types_preserving_missing(df_fe)

        display_values: Dict[str, Any] = {}
        for name, transformer, cols in self.column_transformer.transformers_:
            if name == "numeric":
                imputer = transformer.named_steps["imputer"]
                stats = getattr(imputer, "statistics_", None)
                for idx, col in enumerate(cols):
                    val = df_aligned[col].iloc[0]
                    if pd.isna(val) and stats is not None and idx < len(stats):
                        val = stats[idx]
                    if pd.notna(val):
                        fval = float(val)
                        display_values[col] = int(fval) if fval.is_integer() else round(fval, 4)
            elif name == "categorical":
                imputer = transformer.named_steps["imputer"]
                ohe = transformer.named_steps["encoder"]
                stats = getattr(imputer, "statistics_", None)
                for idx, col in enumerate(cols):
                    actual = df_aligned[col].iloc[0]
                    if pd.isna(actual) and stats is not None and idx < len(stats):
                        actual = stats[idx]
                    actual_str = str(actual) if pd.notna(actual) else "Unknown"
                    for cat in ohe.categories_[idx]:
                        cat_str = str(cat)
                        out_name = f"{col}_{cat_str}"
                        display_values[out_name] = {
                            "column": col,
                            "category": cat_str,
                            "actual": actual_str,
                            "is_match": actual_str == cat_str,
                        }
        return display_values

    def _normalize_input_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Match incoming inference column names (including snake_case vs CamelCase)
        to the raw training column names when an exact match is absent.
        """
        if not self.raw_input_columns_:
            return df
        df = df.copy()
        norm_lookup = {
            c.lower().replace("_", ""): c for c in df.columns
        }
        for train_col in self.raw_input_columns_:
            if train_col in df.columns:
                continue
            matched = norm_lookup.get(train_col.lower().replace("_", ""))
            if matched is not None:
                df[train_col] = df[matched]
        return df

    def _align_types_preserving_missing(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Ensure expected columns exist and have consistent dtypes while keeping
        missing values as NaN so the fitted SimpleImputer applies identical logic
        at training and inference time.
        """
        df = df.copy()
        for col in self.numeric_features:
            if col not in df.columns:
                df[col] = np.nan
            else:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        for col in self.categorical_features:
            if col not in df.columns:
                df[col] = pd.Series([np.nan] * len(df), index=df.index, dtype=object)
            else:
                df[col] = df[col].map(lambda v: str(v) if pd.notna(v) else np.nan).astype(object)
        return df

    def _identify_columns(self, df: pd.DataFrame) -> None:
        """Classify DataFrame columns into numeric and categorical."""
        self.numeric_features = [
            c for c in df.columns
            if pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_bool_dtype(df[c])
        ]
        self.categorical_features = [
            c for c in df.columns if c not in self.numeric_features
        ]

    def _build_column_transformer(self) -> ColumnTransformer:
        """Build the sklearn ColumnTransformer with imputation, encoding, and scaling."""
        cfg = self.config or {}
        scale_type = cfg.get("scale_numeric", "standard")
        if scale_type == "standard":
            scaler = StandardScaler()
        elif scale_type == "minmax":
            scaler = MinMaxScaler()
        elif scale_type in ("none", None):
            scaler = None
        else:
            raise ValueError(f"Unsupported scale_numeric option: '{scale_type}'")

        numeric_pipeline_steps: List[Tuple[str, Any]] = [
            ("imputer", SimpleImputer(strategy="median"))
        ]
        if scaler is not None:
            numeric_pipeline_steps.append(("scaler", scaler))
        numeric_pipeline = Pipeline(numeric_pipeline_steps)

        categorical_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ])

        transformers = []
        if self.numeric_features:
            transformers.append(("numeric", numeric_pipeline, self.numeric_features))
        if self.categorical_features:
            transformers.append(("categorical", categorical_pipeline, self.categorical_features))

        return ColumnTransformer(transformers=transformers, remainder="drop")

    def _get_feature_names(self) -> List[str]:
        """Extract human-readable output feature names from fitted transformer."""
        names: List[str] = []
        for name, transformer, cols in self.column_transformer.transformers_:
            if name == "numeric":
                names.extend(cols)
            elif name == "categorical":
                ohe = transformer.named_steps["encoder"]
                names.extend(ohe.get_feature_names_out(cols).tolist())
        return names

    def save(self, path: str) -> None:
        """Serialize the fitted preprocessor to disk using joblib."""
        joblib.dump(self, path)
        logger.info("Preprocessor saved to %s", path)

    @classmethod
    def load(cls, path: str) -> "ChurnPreprocessor":
        """Load a previously fitted preprocessor from disk."""
        obj = joblib.load(path)
        if not isinstance(obj, cls):
            raise TypeError(f"Loaded object is not a ChurnPreprocessor: {type(obj)}")
        return obj
