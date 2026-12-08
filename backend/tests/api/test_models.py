"""
ChurnSense AI — Model Training & Management API Tests

Regression tests covering:
  - Strict JSON compliance (no NaN/Inf) for XGBoost/sklearn hyperparameters
  - End-to-end POST /models/train -> BackgroundTasks -> GET /models flow
    with logistic_regression, random_forest, and xgboost
  - Model activation & prediction readiness
"""

import io
import json

import pytest
from httpx import AsyncClient

from app.ml.training.trainer import ModelTrainer
from tests.conftest import TestSessionFactory
from tests.unit.test_ml_pipeline import make_sample_df


def test_xgboost_hyperparameters_strictly_json_compliant(tmp_path):
    """XGBClassifier hyperparameters (e.g. missing=nan) must serialize without NaN."""
    df = make_sample_df(160)
    csv_path = str(tmp_path / "xgb.csv")
    df.to_csv(csv_path, index=False)

    trainer = ModelTrainer()
    result = trainer.train(
        csv_path=csv_path,
        target_col="Churn",
        algorithm="xgboost",
        cv_folds=3,
        output_dir=str(tmp_path / "models"),
    )
    # PostgreSQL JSON rejects NaN/Infinity; allow_nan=False enforces strict RFC 8259 JSON
    encoded = json.dumps(result["hyperparameters"], allow_nan=False)
    assert '"missing": null' in encoded


@pytest.mark.asyncio
async def test_train_and_list_models_including_xgboost(
    db_session,
    auth_headers: dict,
    monkeypatch,
    tmp_path,
):
    """POST /models/train with LR, RF, and XGBoost should persist all 3 models."""
    import app.services.training_service as ts_module
    from app.core.database import get_db
    from app.main import app

    await db_session.commit()

    async def committing_get_db():
        async with TestSessionFactory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    monkeypatch.setattr(ts_module, "AsyncSessionFactory", TestSessionFactory)
    monkeypatch.setattr(ts_module.settings, "model_store_path", str(tmp_path / "models"))
    monkeypatch.setattr("app.core.config.get_settings", lambda: ts_module.settings)

    app.dependency_overrides[get_db] = committing_get_db
    try:
        async with AsyncClient(app=app, base_url="http://testserver") as ac:
            df = make_sample_df(180)
            csv_bytes = df.to_csv(index=False).encode("utf-8")

            upload_resp = await ac.post(
                "/api/v1/datasets/upload",
                files={"file": ("demo.csv", io.BytesIO(csv_bytes), "text/csv")},
                data={"name": "demo"},
                headers=auth_headers,
            )
            assert upload_resp.status_code == 201
            dataset_id = upload_resp.json()["id"]

            train_resp = await ac.post(
                "/api/v1/models/train",
                json={
                    "dataset_id": dataset_id,
                    "target_column": "Churn",
                    "algorithms": ["logistic_regression", "random_forest", "xgboost"],
                    "test_split": 0.2,
                    "random_state": 42,
                },
                headers=auth_headers,
            )
            assert train_resp.status_code == 202

            list_resp = await ac.get("/api/v1/models", headers=auth_headers)
            assert list_resp.status_code == 200
            models = list_resp.json()
            assert len(models) == 3
            assert {m["algorithm"] for m in models} == {
                "logistic_regression",
                "random_forest",
                "xgboost",
            }
            for m in models:
                assert m["status"] == "trained"
                assert len(m["metrics"]) == 3  # cv, train, test
                json.dumps(m["hyperparameters"], allow_nan=False)
    finally:
        app.dependency_overrides.clear()
