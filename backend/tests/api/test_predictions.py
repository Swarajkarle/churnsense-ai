"""
ChurnSense AI — Predictions API Tests

Covers:
  - Missing model handling (no active model -> 404, missing artifact file -> 503)
  - Input validation (empty features, negative numeric values, invalid threshold -> 422)
  - End-to-end individual prediction with bundled model + real SHAP background
  - End-to-end bulk CSV prediction & invalid CSV errors
"""

import io
import os
import tempfile

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.training.trainer import ModelTrainer
from app.models.orm import MLModel, User
from tests.unit.test_ml_pipeline import make_sample_df


@pytest.mark.asyncio
async def test_predict_missing_model_returns_404(client: AsyncClient, auth_headers: dict):
    """Predicting when no model exists for the organization should return 404."""
    resp = await client.post(
        "/api/v1/predictions/customer",
        json={"features": {"tenure": 12, "MonthlyCharges": 75.0}},
        headers=auth_headers,
    )
    assert resp.status_code == 404
    assert "No active model found" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_predict_missing_artifact_file_returns_503(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    auth_headers: dict,
):
    """If the DB model points to a missing joblib file, return 503 with clear detail."""
    broken_model = MLModel(
        organization_id=test_user.organization_id,
        name="Broken Model",
        algorithm="logistic_regression",
        status="deployed",
        is_active=True,
        artifact_path="/tmp/definitely_missing_churnsense_model_999.joblib",
        preprocessing_artifact_path="/tmp/definitely_missing_churnsense_model_999.joblib",
    )
    db_session.add(broken_model)
    await db_session.flush()

    resp = await client.post(
        "/api/v1/predictions/customer",
        json={"features": {"tenure": 12, "MonthlyCharges": 75.0}},
        headers=auth_headers,
    )
    assert resp.status_code == 503
    assert "Model artifact unavailable" in resp.json()["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"features": {}},
        {"features": {"tenure": -5, "MonthlyCharges": 50.0}},
        {"features": {"tenure": 12, "MonthlyCharges": -10.0}},
        {"features": {"nested": {"a": 1}}},
        {"features": {"tenure": 12}, "threshold": 1.5},
        {"features": {"tenure": 12}, "threshold": -0.1},
    ],
)
async def test_predict_invalid_inputs_return_422(
    client: AsyncClient,
    auth_headers: dict,
    payload: dict,
):
    """Invalid prediction inputs must fail schema validation with 422."""
    resp = await client.post(
        "/api/v1/predictions/customer",
        json=payload,
        headers=auth_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_predict_individual_and_bulk_success(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    auth_headers: dict,
    tmp_path,
):
    """Train a bundled model, register & activate it, and verify individual + bulk inference."""
    df = make_sample_df(160)
    csv_path = str(tmp_path / "train.csv")
    df.to_csv(csv_path, index=False)

    trainer = ModelTrainer()
    train_res = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="logistic_regression",
        cv_folds=3,
        output_dir=str(tmp_path / "models"),
    )

    ml_model = MLModel(
        id=train_res["model_id"],
        organization_id=test_user.organization_id,
        name="Test LR Bundle",
        algorithm="logistic_regression",
        status="deployed",
        is_active=True,
        artifact_path=train_res["artifact_path"],
        preprocessing_artifact_path=train_res["preprocessor_path"],
        feature_names=train_res["feature_names"],
        hyperparameters=train_res["hyperparameters"],
    )
    db_session.add(ml_model)
    await db_session.flush()

    # Individual prediction
    ind_resp = await client.post(
        "/api/v1/predictions/customer",
        json={
            "features": {
                "tenure": 3,
                "Contract": "Month-to-month",
                "MonthlyCharges": 92.5,
                "TotalCharges": 277.5,
                "PaymentMethod": "Electronic check",
                "SeniorCitizen": 1,
                "Partner": "No",
                "PhoneService": "Yes",
                "PaperlessBilling": "Yes",
            },
            "threshold": 0.5,
        },
        headers=auth_headers,
    )
    assert ind_resp.status_code == 201
    pred_data = ind_resp.json()
    assert 0.0 <= pred_data["churn_probability"] <= 1.0
    assert pred_data["risk_level"] in ("low", "medium", "high", "critical")
    assert pred_data["explanation"] is not None
    assert pred_data["explanation"]["explanation_method"] == "shap"
    factors = (
        pred_data["explanation"]["top_risk_factors"]
        + pred_data["explanation"]["top_protective_factors"]
    )
    by_feat = {f["feature"]: f for f in factors}
    if "tenure" in by_feat:
        assert by_feat["tenure"]["value"] == 3
        assert "3 months" in by_feat["tenure"]["description"]
    if "MonthlyCharges" in by_feat:
        assert by_feat["MonthlyCharges"]["value"] == 92.5
        assert "92.50" in by_feat["MonthlyCharges"]["description"]
    assert isinstance(pred_data["recommendations"], list)

    # Bulk CSV prediction
    bulk_csv = (
        "tenure,Contract,MonthlyCharges,TotalCharges,PaymentMethod,SeniorCitizen\n"
        "2,Month-to-month,90.0,180.0,Electronic check,1\n"
        "60,Two year,40.0,2400.0,Credit card (automatic),0\n"
    ).encode("utf-8")
    bulk_resp = await client.post(
        "/api/v1/predictions/bulk",
        files={"file": ("batch.csv", io.BytesIO(bulk_csv), "text/csv")},
        headers=auth_headers,
    )
    assert bulk_resp.status_code == 201
    bulk_data = bulk_resp.json()
    assert len(bulk_data) == 2

    # Invalid bulk upload (non-CSV)
    bad_bulk = await client.post(
        "/api/v1/predictions/bulk",
        files={"file": ("batch.txt", io.BytesIO(b"not a csv"), "text/plain")},
        headers=auth_headers,
    )
    assert bad_bulk.status_code == 400
