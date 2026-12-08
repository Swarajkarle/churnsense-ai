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


@pytest.mark.asyncio
async def test_users_without_organization_cannot_see_each_others_data(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Two users with organization_id=None must be strictly isolated across all endpoints and analytics."""
    # Register two users without organization_name -> organization_id is None for both
    reg_a = await client.post("/api/v1/auth/register", json={
        "email": "noorg_a@churnsense.ai",
        "password": "UserAPass1",
        "full_name": "No Org User A",
    })
    reg_b = await client.post("/api/v1/auth/register", json={
        "email": "noorg_b@churnsense.ai",
        "password": "UserBPass1",
        "full_name": "No Org User B",
    })
    assert reg_a.status_code == 201 and reg_a.json()["organization_id"] is None
    assert reg_b.status_code == 201 and reg_b.json()["organization_id"] is None
    user_a_id = reg_a.json()["id"]

    login_a = await client.post("/api/v1/auth/login", json={
        "email": "noorg_a@churnsense.ai",
        "password": "UserAPass1",
    })
    login_b = await client.post("/api/v1/auth/login", json={
        "email": "noorg_b@churnsense.ai",
        "password": "UserBPass1",
    })
    headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}
    headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

    # Create a prediction owned by User A (organization_id is None on User A)
    pred_a = Prediction(
        customer_id=None,
        model_id=None,
        created_by=user_a_id,
        churn_probability=0.91,
        churn_prediction=True,
        risk_level="critical",
        prediction_threshold=0.5,
    )
    db_session.add(pred_a)
    await db_session.flush()

    # User A sees their own prediction & analytics; User B sees empty/zero and 403 on User A's prediction
    ov_a = await client.get("/api/v1/analytics/overview", headers=headers_a)
    ov_b = await client.get("/api/v1/analytics/overview", headers=headers_b)
    assert ov_a.status_code == 200
    assert ov_a.json()["customers_at_risk"] == 1
    assert ov_a.json()["predicted_churners"] == 1
    assert ov_b.status_code == 200
    assert ov_b.json()["customers_at_risk"] == 0
    assert ov_b.json()["predicted_churners"] == 0
    assert ov_b.json()["average_churn_probability"] == 0.0

    trend_a = await client.get("/api/v1/analytics/churn", headers=headers_a)
    trend_b = await client.get("/api/v1/analytics/churn", headers=headers_b)
    assert trend_a.status_code == 200 and len(trend_a.json()) == 1
    assert trend_b.status_code == 200 and trend_b.json() == []

    seg_a = await client.get("/api/v1/analytics/segments", headers=headers_a)
    seg_b = await client.get("/api/v1/analytics/segments", headers=headers_b)
    assert seg_a.status_code == 200 and len(seg_a.json()["risk_distribution"]) == 1
    assert seg_b.status_code == 200 and seg_b.json()["risk_distribution"] == []

    preds_b = await client.get("/api/v1/predictions", headers=headers_b)
    assert preds_b.status_code == 200 and preds_b.json() == []

    get_pred_b = await client.get(f"/api/v1/predictions/{pred_a.id}", headers=headers_b)
    assert get_pred_b.status_code == 403

    # Neither user without an organization can upload a dataset under a shared fallback org ID
    import io
    upload_a = await client.post(
        "/api/v1/datasets/upload",
        files={"file": ("a.csv", io.BytesIO(b"tenure,Churn\n1,Yes\n"), "text/csv")},
        data={"name": "User A Dataset"},
        headers=headers_a,
    )
    assert upload_a.status_code == 400
    assert "organization" in upload_a.json()["detail"].lower()

    # Empty lists across resource endpoints for org-less users (never matching NULL-org rows across users)
    for path in ("/api/v1/datasets", "/api/v1/models", "/api/v1/customers", "/api/v1/reports"):
        resp_b = await client.get(path, headers=headers_b)
        assert resp_b.status_code == 200 and resp_b.json() == []
