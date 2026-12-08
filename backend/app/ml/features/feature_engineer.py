"""
ChurnSense AI — Feature Engineering Pipeline

This module defines and documents engineered features that are derived from
raw customer attributes. Every engineered feature includes a rationale
explaining why it exists and what signal it encodes.

Design: All transformations are deterministic and reproducible.
        No feature is blindly created — each is justified below.
"""

from typing import List, Optional

import numpy as np
import pandas as pd


_NON_SERVICE_COLUMNS = {
    "customerid",
    "customer_id",
    "id",
    "gender",
    "partner",
    "dependents",
    "paperlessbilling",
    "paperless_billing",
    "contract",
    "contract_type",
    "paymentmethod",
    "payment_method",
    "internetservice",
    "internet_service",
    "churn",
    "churn_label",
    "seniorcitizen",
    "senior_citizen",
}


# ── Feature Dictionary ──────────────────────────────────────────────────────

FEATURE_DICTIONARY = {
    "tenure_group": {
        "source": ["tenure"],
        "description": "Categorical grouping of tenure into 4 buckets (0-12, 13-24, 25-48, 49+)",
        "rationale": (
            "Raw tenure is continuous but customer behavior often changes in discrete "
            "phases: new customers (0-12 months) are at highest risk, mid-tenure customers "
            "have lower churn rates, while long-tenure customers tend to be more loyal."
        ),
        "encoding": "ordinal",
    },
    "monthly_to_total_ratio": {
        "source": ["monthly_charges", "total_charges"],
        "description": "Ratio of monthly charges to total charges",
        "rationale": (
            "A high ratio indicates the customer has only recently started (high monthly "
            "relative to total spent), which correlates with higher churn risk. "
            "Customers with more total investment are less likely to leave."
        ),
        "encoding": "numeric",
    },
    "service_count": {
        "source": ["services"],
        "description": "Count of subscribed services",
        "rationale": (
            "Customers subscribed to more services have higher switching costs and "
            "engagement depth, both of which reduce churn probability."
        ),
        "encoding": "numeric",
    },
    "is_month_to_month": {
        "source": ["contract_type"],
        "description": "Binary flag: 1 if contract is month-to-month",
        "rationale": (
            "Month-to-month contracts have no lock-in period, making it trivially easy "
            "to churn. This is one of the strongest single churn signals in telecom data."
        ),
        "encoding": "binary",
    },
    "has_tech_support": {
        "source": ["services"],
        "description": "Binary flag: 1 if TechSupport is in subscribed services",
        "rationale": (
            "Tech support subscription reduces frustration-driven churn from unresolved "
            "technical issues, which are a primary churn driver."
        ),
        "encoding": "binary",
    },
    "charge_per_tenure_month": {
        "source": ["total_charges", "tenure"],
        "description": "Average monthly spend over full tenure",
        "rationale": (
            "Derived from total_charges / max(tenure, 1). Captures whether a customer's "
            "spending has been stable, growing, or declining — a proxy for satisfaction."
        ),
        "encoding": "numeric",
    },
    "is_senior_citizen": {
        "source": ["senior_citizen"],
        "description": "Numeric encoding of senior citizen flag",
        "rationale": (
            "Senior citizens show different churn patterns due to different service needs "
            "and comfort with technology. Including this can improve segment-level predictions."
        ),
        "encoding": "binary",
    },
}


class ChurnFeatureEngineer:
    """
    Applies domain-driven feature engineering to a customer DataFrame.

    Only features supported by the dataset are created.
    Column lookup is case-insensitive so both CamelCase (IBM Telco / demo CSV)
    and snake_case payloads behave identically across training and inference.
    """

    def __init__(self) -> None:
        self._fitted = False
        self.service_cols_: Optional[List[str]] = None

    @staticmethod
    def _find_col(df: pd.DataFrame, *candidates: str) -> Optional[str]:
        """Return the first matching column name in df (case-insensitive)."""
        lookup = {col.lower().strip(): col for col in df.columns}
        for candidate in candidates:
            match = lookup.get(candidate.lower())
            if match is not None:
                return match
        return None

    @staticmethod
    def _detect_service_cols(df: pd.DataFrame) -> List[str]:
        """Identify binary Yes/No service columns present in df."""
        service_cols: List[str] = []
        for col in df.columns:
            if col.lower().strip() in _NON_SERVICE_COLUMNS:
                continue
            if df[col].dtype == object:
                lowered = df[col].dropna().astype(str).str.strip().str.lower()
                if lowered.isin(["yes", "no"]).any():
                    service_cols.append(col)
        return service_cols

    def fit(self, df: pd.DataFrame) -> "ChurnFeatureEngineer":
        """Record deterministic schema-level state (such as service columns) from training data."""
        self.service_cols_ = self._detect_service_cols(df)
        self._fitted = True
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply all feature engineering transformations."""
        df = df.copy()
        df = self._add_tenure_group(df)
        df = self._add_monthly_to_total_ratio(df)
        df = self._add_service_count(df)
        df = self._add_contract_flags(df)
        df = self._add_charge_per_tenure(df)
        df = self._add_tech_support_flag(df)
        df = self._add_senior_citizen_flag(df)
        return df

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(df).transform(df)

    # ── Individual feature engineering methods ───────────────────────────────

    def _add_tenure_group(self, df: pd.DataFrame) -> pd.DataFrame:
        """Segment customers by tenure phase."""
        tenure_col = self._find_col(df, "tenure")
        if tenure_col is None:
            return df

        def _group(t):
            if pd.isna(t):
                return "unknown"
            try:
                t = float(t)
            except (TypeError, ValueError):
                return "unknown"
            if t <= 12:
                return "new"        # 0-12 months — highest churn risk
            elif t <= 24:
                return "developing"  # 13-24 months
            elif t <= 48:
                return "established"  # 25-48 months
            else:
                return "loyal"      # 49+ months — lowest churn risk

        df["tenure_group"] = df[tenure_col].apply(_group)
        return df

    def _add_monthly_to_total_ratio(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ratio of current monthly charges to lifetime total charges."""
        monthly_col = self._find_col(df, "monthly_charges", "MonthlyCharges")
        total_col = self._find_col(df, "total_charges", "TotalCharges")
        if monthly_col is None or total_col is None:
            return df
        # Coerce total_charges to numeric (raw data sometimes has spaces)
        monthly = pd.to_numeric(df[monthly_col], errors="coerce")
        total = pd.to_numeric(df[total_col], errors="coerce")
        df["monthly_to_total_ratio"] = monthly / total.replace(0, np.nan)
        df["monthly_to_total_ratio"] = df["monthly_to_total_ratio"].fillna(1.0)
        return df

    def _add_service_count(self, df: pd.DataFrame) -> pd.DataFrame:
        """Count binary yes/no service columns deterministically."""
        if self._fitted and self.service_cols_ is not None:
            service_cols = list(self.service_cols_)
        else:
            service_cols = self._detect_service_cols(df)

        if not service_cols:
            df["service_count"] = 0
            return df

        counts = np.zeros(len(df), dtype=int)
        for col in service_cols:
            matched_col = self._find_col(df, col)
            if matched_col is not None:
                is_yes = df[matched_col].fillna("").astype(str).str.strip().str.lower() == "yes"
                counts += is_yes.to_numpy(dtype=int)
        df["service_count"] = counts
        return df

    def _add_contract_flags(self, df: pd.DataFrame) -> pd.DataFrame:
        """Binary flags for contract type."""
        contract_col = self._find_col(df, "contract", "contract_type", "Contract")
        if contract_col is not None:
            df["is_month_to_month"] = (
                df[contract_col].fillna("").astype(str).str.strip().str.lower() == "month-to-month"
            ).astype(int)
        return df

    def _add_charge_per_tenure(self, df: pd.DataFrame) -> pd.DataFrame:
        """Average charge per month of tenure."""
        total_col = self._find_col(df, "total_charges", "TotalCharges")
        tenure_col = self._find_col(df, "tenure")
        if total_col is None or tenure_col is None:
            return df
        total = pd.to_numeric(df[total_col], errors="coerce")
        tenure = pd.to_numeric(df[tenure_col], errors="coerce").replace(0, 1)
        df["charge_per_tenure_month"] = (total / tenure).fillna(0.0)
        return df

    def _add_tech_support_flag(self, df: pd.DataFrame) -> pd.DataFrame:
        """Binary flag: 1 if TechSupport is active."""
        tech_col = self._find_col(df, "tech_support", "TechSupport")
        if tech_col is not None:
            df["has_tech_support"] = (
                df[tech_col].fillna("").astype(str).str.strip().str.lower() == "yes"
            ).astype(int)
        return df

    def _add_senior_citizen_flag(self, df: pd.DataFrame) -> pd.DataFrame:
        """Binary numeric encoding of senior citizen status."""
        senior_col = self._find_col(df, "senior_citizen", "SeniorCitizen")
        if senior_col is not None:
            vals = pd.to_numeric(df[senior_col], errors="coerce")
            if vals.isna().any():
                str_map = {"yes": 1, "true": 1, "1": 1, "no": 0, "false": 0, "0": 0}
                mapped = df[senior_col].astype(str).str.strip().str.lower().map(str_map)
                vals = vals.fillna(mapped)
            df["is_senior_citizen"] = vals.fillna(0).astype(int)
        return df
