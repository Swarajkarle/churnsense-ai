"""
ChurnSense AI — Dataset Validation & ML Pipeline Unit Tests

Tests cover:
  - Valid CSV validation
  - Empty CSV
  - Missing columns
  - Data type detection
  - Feature engineering
  - Preprocessing pipeline
  - Model training (fast, small dataset)
"""

import io
import tempfile

import numpy as np
import pandas as pd
import pytest

from app.ml.features.feature_engineer import ChurnFeatureEngineer
from app.ml.preprocessing.preprocessor import ChurnPreprocessor
from app.services.dataset_service import DatasetService


# ── Sample Data ───────────────────────────────────────────────────────────────

def make_sample_df(n_rows: int = 100) -> pd.DataFrame:
    """Generate a minimal synthetic churn dataset for testing."""
    import random
    random.seed(42)
    np.random.seed(42)
    return pd.DataFrame({
        "customerID": [f"C{i:04d}" for i in range(n_rows)],
        "gender": np.random.choice(["Male", "Female"], n_rows),
        "SeniorCitizen": np.random.randint(0, 2, n_rows),
        "Partner": np.random.choice(["Yes", "No"], n_rows),
        "tenure": np.random.randint(1, 72, n_rows),
        "PhoneService": np.random.choice(["Yes", "No"], n_rows),
        "Contract": np.random.choice(["Month-to-month", "One year", "Two year"], n_rows),
        "PaperlessBilling": np.random.choice(["Yes", "No"], n_rows),
        "PaymentMethod": np.random.choice(
            ["Electronic check", "Mailed check", "Bank transfer", "Credit card"],
            n_rows,
        ),
        "MonthlyCharges": np.random.uniform(18, 120, n_rows).round(2),
        "TotalCharges": np.random.uniform(18, 8000, n_rows).round(2),
        "Churn": np.random.choice(["Yes", "No"], n_rows, p=[0.27, 0.73]),
    })


# ── Feature Engineering Tests ─────────────────────────────────────────────────

def test_feature_engineer_tenure_group():
    """Tenure group should correctly classify customers into phases."""
    df = pd.DataFrame({"tenure": [3, 18, 36, 60]})
    fe = ChurnFeatureEngineer()
    result = fe.transform(df)
    assert "tenure_group" in result.columns
    assert result.loc[0, "tenure_group"] == "new"
    assert result.loc[1, "tenure_group"] == "developing"
    assert result.loc[2, "tenure_group"] == "established"
    assert result.loc[3, "tenure_group"] == "loyal"


def test_feature_engineer_monthly_to_total_ratio():
    """Monthly-to-total ratio should be computed correctly."""
    df = pd.DataFrame({
        "monthly_charges": [50.0, 80.0],
        "total_charges": [200.0, 400.0],
    })
    fe = ChurnFeatureEngineer()
    result = fe.transform(df)
    assert "monthly_to_total_ratio" in result.columns
    assert abs(result.loc[0, "monthly_to_total_ratio"] - 0.25) < 1e-6


def test_feature_engineer_service_count():
    """Service count should count Yes values in service-like columns."""
    df = pd.DataFrame({
        "PhoneService": ["Yes", "No"],
        "OnlineSecurity": ["No", "Yes"],
        "StreamingTV": ["Yes", "Yes"],
    })
    fe = ChurnFeatureEngineer()
    result = fe.transform(df)
    assert "service_count" in result.columns
    assert result.loc[0, "service_count"] == 2
    assert result.loc[1, "service_count"] == 2


def test_feature_engineer_missing_columns_graceful():
    """Feature engineer should not raise if source columns are missing."""
    df = pd.DataFrame({"some_other_col": [1, 2, 3]})
    fe = ChurnFeatureEngineer()
    result = fe.transform(df)  # Should not raise
    assert len(result) == 3


# ── Preprocessing Tests ───────────────────────────────────────────────────────

def test_preprocessor_fit_transform():
    """Preprocessor should produce a valid (X, y) pair from a training DataFrame."""
    df = make_sample_df(200)
    pp = ChurnPreprocessor()
    X, y = pp.fit_transform(df, target_col="Churn")
    assert X.ndim == 2
    assert len(y) == 200
    assert set(np.unique(y)) <= {0, 1}
    assert X.shape[0] == 200


def test_preprocessor_missing_target_raises():
    """Missing target column should raise ValueError."""
    df = make_sample_df(50)
    pp = ChurnPreprocessor()
    with pytest.raises(ValueError, match="Target column"):
        pp.fit_transform(df, target_col="NonExistentColumn")


def test_preprocessor_transform_consistency():
    """Transform output shape should match fit_transform output shape."""
    df = make_sample_df(200)
    pp = ChurnPreprocessor()
    X_train, _ = pp.fit_transform(df.iloc[:150].copy(), target_col="Churn")
    X_test = pp.transform(df.iloc[150:].copy().drop(columns=["Churn"]))
    assert X_train.shape[1] == X_test.shape[1]  # Same number of features


def test_preprocessor_save_load(tmp_path):
    """Serialized preprocessor should produce identical results when loaded."""
    df = make_sample_df(150)
    pp = ChurnPreprocessor()
    X_original, _ = pp.fit_transform(df, target_col="Churn")

    path = str(tmp_path / "test_preprocessor.joblib")
    pp.save(path)

    loaded_pp = ChurnPreprocessor.load(path)
    X_loaded = loaded_pp.transform(df.drop(columns=["Churn"]))
    np.testing.assert_array_almost_equal(X_original, X_loaded)


# ── Model Training Tests ──────────────────────────────────────────────────────

def test_model_training_logistic_regression(tmp_path):
    """Logistic regression training should produce valid metrics."""
    from app.ml.training.trainer import ModelTrainer

    df = make_sample_df(300)
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        df.to_csv(f.name, index=False)
        csv_path = f.name

    trainer = ModelTrainer()
    result = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="logistic_regression",
        test_split=0.2,
        output_dir=str(tmp_path),
    )

    assert "model_id" in result
    assert "metrics" in result
    test_metrics = next(m for m in result["metrics"] if m["split"] == "test")
    assert 0.0 <= test_metrics["accuracy"] <= 1.0
    assert 0.0 <= test_metrics["f1_score"] <= 1.0


def test_model_training_random_forest(tmp_path):
    """Random forest training should complete and produce feature importances."""
    from app.ml.training.trainer import ModelTrainer

    df = make_sample_df(300)
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        df.to_csv(f.name, index=False)
        csv_path = f.name

    trainer = ModelTrainer()
    result = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="random_forest",
        test_split=0.2,
        output_dir=str(tmp_path),
    )

    test_metrics = next(m for m in result["metrics"] if m["split"] == "test")
    assert test_metrics.get("feature_importances") is not None


# ── Recommendation Engine Tests ───────────────────────────────────────────────

def test_recommendation_engine_high_risk():
    """High-risk customer should always receive direct outreach recommendation."""
    from app.services.recommendation_engine import RetentionRecommendationEngine

    engine = RetentionRecommendationEngine()
    recs = engine.generate(
        churn_probability=0.85,
        risk_level="high",
        features={"tenure": 3, "contract": "Month-to-month", "monthly_charges": 95},
        shap_top_factors=[],
    )
    categories = {r["category"] for r in recs}
    assert "success_outreach" in categories
    assert "contract_upgrade" in categories


def test_recommendation_engine_low_risk():
    """Low-risk customer should not receive urgent outreach."""
    from app.services.recommendation_engine import RetentionRecommendationEngine

    engine = RetentionRecommendationEngine()
    recs = engine.generate(
        churn_probability=0.12,
        risk_level="low",
        features={"tenure": 48, "contract": "Two year", "monthly_charges": 45},
        shap_top_factors=[],
    )
    categories = {r["category"] for r in recs}
    assert "success_outreach" not in categories


def test_recommendations_all_have_rationale():
    """Every recommendation should have a rationale field."""
    from app.services.recommendation_engine import RetentionRecommendationEngine

    engine = RetentionRecommendationEngine()
    recs = engine.generate(
        churn_probability=0.65,
        risk_level="high",
        features={
            "tenure": 5, "contract": "Month-to-month",
            "monthly_charges": 92, "service_count": 1,
        },
        shap_top_factors=[{"feature": "is_month_to_month", "shap_value": 0.4}],
    )
    for rec in recs:
        assert rec.get("rationale"), f"Missing rationale in recommendation: {rec['title']}"


# ── Leakage Prevention, Reproducibility & SHAP Tests ──────────────────────────

def test_preprocessor_drops_identifier_columns():
    """Identifier columns like customerID must be dropped and never one-hot encoded."""
    df = make_sample_df(120)
    pp = ChurnPreprocessor()
    X, _ = pp.fit_transform(df, target_col="Churn")
    assert X.shape[0] == 120
    assert not any("customerid" in name.lower() for name in pp.feature_names_out)


def test_preprocessor_no_test_leakage_and_missing_value_parity():
    """
    Fitting on training split must not leak test statistics, and inference missing
    values must be imputed identically to training medians rather than 0.0.
    """
    train_df = pd.DataFrame({
        "tenure": [10, 10, 10, 10, 10, 10],
        "MonthlyCharges": [50.0, 50.0, 50.0, 50.0, 50.0, 50.0],
        "TotalCharges": [500.0, 500.0, 500.0, 500.0, 500.0, 500.0],
        "Contract": ["Month-to-month"] * 3 + ["Two year"] * 3,
        "Churn": ["Yes", "Yes", "Yes", "No", "No", "No"],
    })
    pp = ChurnPreprocessor(config={"scale_numeric": "none"})
    pp.fit_transform(train_df, target_col="Churn")

    # Row with missing MonthlyCharges must match a row explicitly having training median 50.0
    row_missing = pd.DataFrame({
        "tenure": [10],
        "MonthlyCharges": [np.nan],
        "TotalCharges": [500.0],
        "Contract": ["Month-to-month"],
    })
    row_median = pd.DataFrame({
        "tenure": [10],
        "MonthlyCharges": [50.0],
        "TotalCharges": [500.0],
        "Contract": ["Month-to-month"],
    })
    np.testing.assert_array_almost_equal(pp.transform(row_missing), pp.transform(row_median))


def test_preprocessor_camelcase_snakecase_parity():
    """CamelCase CSV schema and snake_case inference payloads must transform identically."""
    df = make_sample_df(100)
    pp = ChurnPreprocessor()
    pp.fit_transform(df, target_col="Churn")

    camel_row = pd.DataFrame([{
        "tenure": 12,
        "Contract": "Month-to-month",
        "MonthlyCharges": 75.5,
        "TotalCharges": 906.0,
        "PaymentMethod": "Electronic check",
        "SeniorCitizen": 1,
        "Partner": "No",
        "PhoneService": "Yes",
        "PaperlessBilling": "Yes",
        "gender": "Male",
    }])
    snake_row = pd.DataFrame([{
        "tenure": 12,
        "contract": "Month-to-month",
        "monthly_charges": 75.5,
        "total_charges": 906.0,
        "payment_method": "Electronic check",
        "senior_citizen": 1,
        "partner": "No",
        "phone_service": "Yes",
        "paperless_billing": "Yes",
        "gender": "Male",
    }])
    np.testing.assert_array_almost_equal(pp.transform(camel_row), pp.transform(snake_row))


def test_training_reproducible_and_bundles_metadata(tmp_path):
    """Training with identical seeds must produce reproducible metrics and complete bundle metadata."""
    import joblib
    from app.ml.training.trainer import ModelTrainer

    df = make_sample_df(240)
    csv_path = str(tmp_path / "data.csv")
    df.to_csv(csv_path, index=False)

    trainer = ModelTrainer()
    r1 = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="logistic_regression",
        random_state=123,
        cv_folds=3,
        output_dir=str(tmp_path / "run1"),
    )
    r2 = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="logistic_regression",
        random_state=123,
        cv_folds=3,
        output_dir=str(tmp_path / "run2"),
    )

    assert r1["cv_metrics"] == r2["cv_metrics"]
    assert r1["metrics"] == r2["metrics"]

    test_m = next(m for m in r1["metrics"] if m["split"] == "test")
    for metric_key in ("roc_auc", "pr_auc", "precision", "recall", "f1_score"):
        assert test_m[metric_key] is not None
        assert r1["cv_metrics"][metric_key] is not None

    bundle = joblib.load(r1["artifact_path"])
    assert {"pipeline", "preprocessor", "model", "background_data", "metadata"} <= set(bundle.keys())
    meta = bundle["metadata"]
    assert meta["seed"] == 123
    assert len(meta["dataset_sha256"]) == 64
    assert "scikit_learn" in meta["library_versions"]
    assert "cv" in meta["metrics"] and "test" in meta["metrics"]


def test_training_imbalance_smote_and_benchmark_cv_selection(tmp_path):
    """Benchmarking must evaluate CV + held-out test and select strictly via CV."""
    from app.ml.training.trainer import ModelTrainer

    df = make_sample_df(200)
    csv_path = str(tmp_path / "bench.csv")
    df.to_csv(csv_path, index=False)

    trainer = ModelTrainer()
    smote_res = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="logistic_regression",
        preprocessing_config={"handle_imbalance": "smote", "scale_numeric": "minmax"},
        cv_folds=3,
        output_dir=str(tmp_path / "smote"),
    )
    assert smote_res["cv_metrics"]["roc_auc"] is not None

    bench = trainer.benchmark(
        csv_path=csv_path,
        target_col="Churn",
        algorithms=["logistic_regression", "decision_tree"],
        cv_folds=3,
        output_dir=str(tmp_path / "bench"),
    )
    assert bench["selected_algorithm"] in ("logistic_regression", "decision_tree")
    assert "cv." in bench["selection_basis"]
    expected_winner = max(
        bench["results"].items(),
        key=lambda item: (
            item[1]["cv_metrics"]["roc_auc"] or 0.0,
            item[1]["cv_metrics"]["pr_auc"] or 0.0,
            item[1]["cv_metrics"]["f1_score"] or 0.0,
        ),
    )[0]
    assert bench["selected_algorithm"] == expected_winner


def test_shap_explainer_with_real_training_background(tmp_path):
    """SHAP LinearExplainer and TreeExplainer must use real training background data."""
    import joblib
    from app.ml.evaluation.explainer import ExplainabilityService
    from app.ml.training.trainer import ModelTrainer

    df = make_sample_df(200)
    csv_path = str(tmp_path / "shap.csv")
    df.to_csv(csv_path, index=False)

    trainer = ModelTrainer()
    explainer = ExplainabilityService()
    sample = df.drop(columns=["Churn"]).iloc[[0]]

    for algo in ("logistic_regression", "random_forest"):
        res = trainer.train(
            csv_path=csv_path,
            target_col="Churn",
            algorithm=algo,
            cv_folds=3,
            output_dir=str(tmp_path / algo),
        )
        bundle = joblib.load(res["artifact_path"])
        X = bundle["preprocessor"].transform(sample)
        exp = explainer.explain(
            bundle["model"],
            X,
            bundle["preprocessor"].feature_names_out,
            background_data=bundle["background_data"],
        )
        assert exp["explanation_method"] == "shap"
        assert any(abs(v) > 1e-9 for v in exp["shap_values"].values())

    # Without background data, linear model should fall back cleanly rather than return all zeros
    lr_bundle = joblib.load(
        next((tmp_path / "logistic_regression").glob("model_*.joblib"))
    )
    X_lr = lr_bundle["preprocessor"].transform(sample)
    fallback_exp = explainer.explain(
        lr_bundle["model"],
        X_lr,
        lr_bundle["preprocessor"].feature_names_out,
        background_data=None,
    )
    assert fallback_exp["explanation_method"] == "feature_importance"


def test_shap_displays_original_unscaled_values_across_feature_types(tmp_path):
    """
    SHAP attributions must be computed on scaled features, while displayed factor
    values and descriptions must show original unscaled numeric, categorical,
    and derived feature values.
    """
    import joblib
    from app.ml.evaluation.explainer import ExplainabilityService
    from app.ml.training.trainer import ModelTrainer

    df = make_sample_df(200)
    csv_path = str(tmp_path / "display.csv")
    df.to_csv(csv_path, index=False)

    trainer = ModelTrainer()
    res = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="logistic_regression",
        preprocessing_config={"scale_numeric": "standard", "handle_imbalance": "class_weight"},
        cv_folds=3,
        output_dir=str(tmp_path / "models"),
    )
    bundle = joblib.load(res["artifact_path"])
    pp = bundle["preprocessor"]
    explainer = ExplainabilityService()

    sample = pd.DataFrame([{
        "tenure": 12,
        "Contract": "Month-to-month",
        "MonthlyCharges": 70.5,
        "TotalCharges": 846.0,
        "PaymentMethod": "Electronic check",
        "SeniorCitizen": 0,
        "Partner": "No",
        "PhoneService": "Yes",
        "PaperlessBilling": "Yes",
        "gender": "Female",
    }])
    X = pp.transform(sample)
    display_values = pp.get_display_feature_values(sample)

    # Numeric, derived, and categorical display values must be unscaled/original
    assert display_values["tenure"] == 12
    assert display_values["MonthlyCharges"] == 70.5
    assert display_values["TotalCharges"] == 846.0
    assert display_values["is_month_to_month"] == 1
    assert display_values["is_senior_citizen"] == 0
    assert display_values["service_count"] == 1
    assert display_values["charge_per_tenure_month"] == 70.5
    assert abs(display_values["monthly_to_total_ratio"] - (70.5 / 846.0)) < 1e-3
    assert display_values["Contract_Month-to-month"]["actual"] == "Month-to-month"
    assert display_values["Contract_Month-to-month"]["is_match"] is True
    assert display_values["tenure_group_new"]["actual"] == "new"
    assert display_values["tenure_group_new"]["is_match"] is True

    exp_raw = explainer.explain(
        bundle["model"], X, pp.feature_names_out, background_data=bundle["background_data"]
    )
    exp_disp = explainer.explain(
        bundle["model"],
        X,
        pp.feature_names_out,
        background_data=bundle["background_data"],
        display_values=display_values,
    )

    # SHAP math must remain identical
    assert exp_disp["shap_values"] == exp_raw["shap_values"]
    assert exp_disp["base_value"] == exp_raw["base_value"]

    all_factors = exp_disp["top_risk_factors"] + exp_disp["top_protective_factors"]
    by_feat = {f["feature"]: f for f in all_factors}
    if "tenure" in by_feat:
        assert by_feat["tenure"]["value"] == 12
        assert "12 months" in by_feat["tenure"]["description"]
    if "MonthlyCharges" in by_feat:
        assert by_feat["MonthlyCharges"]["value"] == 70.5
        assert "70.50" in by_feat["MonthlyCharges"]["description"]
    for feat, f in by_feat.items():
        if isinstance(display_values.get(feat), dict):
            assert f["value"] == display_values[feat]["actual"]
        elif feat in display_values:
            assert f["value"] == display_values[feat]
