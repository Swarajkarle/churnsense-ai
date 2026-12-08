"""
ChurnSense AI — Analytics Multi-Tenant Isolation Tests

Verifies that analytics endpoints strictly isolate data by organization_id.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.orm import Customer, MLModel, Organization, Prediction, User


@pytest.mark.asyncio
async def test_analytics_isolated_by_organization(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    auth_headers: dict,
):
    """Org B must never see Org A's customers, predictions, trends, or model metrics."""
    # Seed Org A data (test_user belongs to Org A)
    customer_a = Customer(
        organization_id=test_user.organization_id,
        external_id="ORG-A-1",
        name="Alice OrgA",
        contract_type="Month-to-month",
        payment_method="Electronic check",
        churn_label=True,
    )
    model_a = MLModel(
        organization_id=test_user.organization_id,
        name="OrgA RF",
        algorithm="random_forest",
        status="deployed",
        is_active=True,
    )
    db_session.add_all([customer_a, model_a])
    await db_session.flush()

    pred_a = Prediction(
        customer_id=str(customer_a.id),
        model_id=str(model_a.id),
        created_by=str(test_user.id),
        churn_probability=0.88,
        churn_prediction=True,
        risk_level="critical",
        prediction_threshold=0.5,
    )
    db_session.add(pred_a)
    await db_session.flush()

    # Create Org B + user
    org_b = Organization(name="Org B", slug="org-b")
    db_session.add(org_b)
    await db_session.flush()

    user_b = User(
        email="orgb@churnsense.ai",
        hashed_password=hash_password("OrgBPass1"),
        full_name="Org B Admin",
        role="admin",
        organization_id=str(org_b.id),
    )
    db_session.add(user_b)
    await db_session.flush()
    headers_b = {"Authorization": f"Bearer {create_access_token(str(user_b.id))}"}

    # Org A sees its own data
    ov_a = await client.get("/api/v1/analytics/overview", headers=auth_headers)
    assert ov_a.status_code == 200
    assert ov_a.json()["total_customers"] == 1
    assert ov_a.json()["customers_at_risk"] == 1
    assert ov_a.json()["predicted_churners"] == 1
    assert ov_a.json()["active_model_name"] == "OrgA RF"

    # Org B sees strictly zero / empty state
    ov_b = await client.get("/api/v1/analytics/overview", headers=headers_b)
    assert ov_b.status_code == 200
    assert ov_b.json()["total_customers"] == 0
    assert ov_b.json()["customers_at_risk"] == 0
    assert ov_b.json()["predicted_churners"] == 0
    assert ov_b.json()["average_churn_probability"] == 0.0
    assert ov_b.json()["active_model_name"] is None

    trend_a = await client.get("/api/v1/analytics/churn", headers=auth_headers)
    trend_b = await client.get("/api/v1/analytics/churn", headers=headers_b)
    assert trend_a.status_code == 200 and len(trend_a.json()) == 1
    assert trend_b.status_code == 200 and trend_b.json() == []

    seg_a = await client.get("/api/v1/analytics/segments", headers=auth_headers)
    seg_b = await client.get("/api/v1/analytics/segments", headers=headers_b)
    assert seg_a.status_code == 200 and len(seg_a.json()["risk_distribution"]) == 1
    assert seg_b.status_code == 200
    assert seg_b.json()["by_contract"] == []
    assert seg_b.json()["by_payment_method"] == []
    assert seg_b.json()["risk_distribution"] == []
