"""
ChurnSense AI — Analytics Service

Computes KPIs and chart data from real database records.
No fake or hardcoded metrics are returned.
If no data exists, appropriate zeros and empty states are returned.
"""

from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlalchemy import Integer, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.orm import Customer, MLModel, ModelMetric, Prediction, User
from app.schemas.schemas import (
    ChurnTrendPoint,
    OverviewAnalyticsResponse,
    SegmentAnalyticsResponse,
)

logger = get_logger(__name__)


def _org_prediction_filter(organization_id: Optional[str], user_id: Optional[str] = None):
    """Restrict Prediction queries to organization_id, or to user_id when org-less."""
    if organization_id:
        return or_(
            MLModel.organization_id == organization_id,
            User.organization_id == organization_id,
        )
    if user_id:
        return Prediction.created_by == str(user_id)
    return Prediction.id.is_(None)


class AnalyticsService:
    """Computes analytics KPIs from database records."""

    async def get_overview(
        self,
        organization_id: Optional[str],
        db: AsyncSession,
        user_id: Optional[str] = None,
    ) -> OverviewAnalyticsResponse:
        """Compute executive dashboard KPIs scoped to the caller's organization or user."""
        if not organization_id and not user_id:
            return OverviewAnalyticsResponse(
                total_customers=0,
                customers_at_risk=0,
                predicted_churners=0,
                average_churn_probability=0.0,
                retention_opportunity_count=0,
                active_model_accuracy=None,
                active_model_precision=None,
                active_model_recall=None,
                active_model_f1=None,
                active_model_roc_auc=None,
                active_model_name=None,
            )

        org_filter = _org_prediction_filter(organization_id, user_id)

        # Customer counts (only when scoped to an organization)
        if organization_id:
            total_customers = await db.scalar(
                select(func.count()).select_from(Customer).where(
                    Customer.organization_id == organization_id
                )
            ) or 0
        else:
            total_customers = 0

        # Organization- or user-scoped predictions
        at_risk = await db.scalar(
            select(func.count(Prediction.id))
            .select_from(Prediction)
            .outerjoin(MLModel, Prediction.model_id == MLModel.id)
            .outerjoin(User, Prediction.created_by == User.id)
            .where(org_filter, Prediction.risk_level.in_(["high", "critical"]))
        ) or 0

        predicted_churners = await db.scalar(
            select(func.count(Prediction.id))
            .select_from(Prediction)
            .outerjoin(MLModel, Prediction.model_id == MLModel.id)
            .outerjoin(User, Prediction.created_by == User.id)
            .where(org_filter, Prediction.churn_prediction == True)
        ) or 0

        avg_prob_result = await db.execute(
            select(func.avg(Prediction.churn_probability))
            .select_from(Prediction)
            .outerjoin(MLModel, Prediction.model_id == MLModel.id)
            .outerjoin(User, Prediction.created_by == User.id)
            .where(org_filter)
        )
        avg_prob = float(avg_prob_result.scalar() or 0.0)

        # Active model metrics (only when scoped to an organization)
        active_model = None
        if organization_id:
            model_result = await db.execute(
                select(MLModel).where(
                    MLModel.organization_id == organization_id,
                    MLModel.is_active == True,
                )
            )
            active_model = model_result.scalar_one_or_none()

        model_name = None
        accuracy = precision = recall = f1 = roc_auc = None

        if active_model:
            model_name = active_model.name
            metrics_result = await db.execute(
                select(ModelMetric).where(
                    ModelMetric.model_id == str(active_model.id),
                    ModelMetric.split == "test",
                )
            )
            test_metrics = metrics_result.scalar_one_or_none()
            if test_metrics:
                accuracy = test_metrics.accuracy
                precision = test_metrics.precision
                recall = test_metrics.recall
                f1 = test_metrics.f1_score
                roc_auc = test_metrics.roc_auc

        return OverviewAnalyticsResponse(
            total_customers=total_customers,
            customers_at_risk=at_risk,
            predicted_churners=predicted_churners,
            average_churn_probability=round(avg_prob, 4),
            retention_opportunity_count=at_risk,
            active_model_accuracy=accuracy,
            active_model_precision=precision,
            active_model_recall=recall,
            active_model_f1=f1,
            active_model_roc_auc=roc_auc,
            active_model_name=model_name,
        )

    async def get_churn_trend(
        self,
        organization_id: Optional[str],
        db: AsyncSession,
        user_id: Optional[str] = None,
    ) -> List[ChurnTrendPoint]:
        """Return monthly churn trend from organization- or user-scoped prediction history."""
        if not organization_id and not user_id:
            return []

        org_filter = _org_prediction_filter(organization_id, user_id)
        result = await db.execute(
            select(Prediction.created_at, Prediction.churn_prediction)
            .select_from(Prediction)
            .outerjoin(MLModel, Prediction.model_id == MLModel.id)
            .outerjoin(User, Prediction.created_by == User.id)
            .where(org_filter)
            .order_by(Prediction.created_at)
        )

        buckets: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "churned": 0})
        for created_at, churn_pred in result.all():
            if created_at is None:
                continue
            period = created_at.strftime("%Y-%m")
            buckets[period]["total"] += 1
            if churn_pred:
                buckets[period]["churned"] += 1

        trend = []
        for period in sorted(buckets.keys())[-12:]:
            total = buckets[period]["total"]
            churned = buckets[period]["churned"]
            trend.append(ChurnTrendPoint(
                period=period,
                total=total,
                churned=churned,
                churn_rate=round(churned / max(total, 1), 4),
            ))
        return trend

    async def get_segment_analytics(
        self,
        organization_id: Optional[str],
        db: AsyncSession,
        user_id: Optional[str] = None,
    ) -> SegmentAnalyticsResponse:
        """Return churn breakdown by customer segments scoped to organization or user."""
        if not organization_id and not user_id:
            return SegmentAnalyticsResponse(
                by_contract=[],
                by_tenure_group=[],
                by_payment_method=[],
                risk_distribution=[],
            )

        org_filter = _org_prediction_filter(organization_id, user_id)

        if organization_id:
            # By contract type
            contract_result = await db.execute(
                select(
                    Customer.contract_type,
                    func.count().label("total"),
                    func.sum(case((Customer.churn_label == True, 1), else_=0)).label("churned"),
                )
                .where(Customer.organization_id == organization_id)
                .group_by(Customer.contract_type)
            )
            by_contract = [
                {
                    "contract_type": r.contract_type or "Unknown",
                    "total": r.total,
                    "churned": int(r.churned or 0),
                    "churn_rate": round(int(r.churned or 0) / max(r.total, 1), 4),
                }
                for r in contract_result.all()
            ]

            # By payment method
            payment_result = await db.execute(
                select(
                    Customer.payment_method,
                    func.count().label("total"),
                    func.sum(case((Customer.churn_label == True, 1), else_=0)).label("churned"),
                )
                .where(Customer.organization_id == organization_id)
                .group_by(Customer.payment_method)
            )
            by_payment = [
                {
                    "payment_method": r.payment_method or "Unknown",
                    "total": r.total,
                    "churned": int(r.churned or 0),
                    "churn_rate": round(int(r.churned or 0) / max(r.total, 1), 4),
                }
                for r in payment_result.all()
            ]
        else:
            by_contract = []
            by_payment = []

        # Risk distribution from organization- or user-scoped predictions
        risk_result = await db.execute(
            select(
                Prediction.risk_level,
                func.count(Prediction.id).label("count"),
            )
            .select_from(Prediction)
            .outerjoin(MLModel, Prediction.model_id == MLModel.id)
            .outerjoin(User, Prediction.created_by == User.id)
            .where(org_filter)
            .group_by(Prediction.risk_level)
        )
        risk_distribution = [
            {"risk_level": r.risk_level, "count": r.count}
            for r in risk_result.all()
        ]

        return SegmentAnalyticsResponse(
            by_contract=by_contract,
            by_tenure_group=[],
            by_payment_method=by_payment,
            risk_distribution=risk_distribution,
        )
