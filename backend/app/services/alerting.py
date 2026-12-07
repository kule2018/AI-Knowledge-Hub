from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.models import AlertEvent, AlertRule, QueryLog, UsageRecord


def evaluate_rules(db: Session) -> list[AlertEvent]:
    now = datetime.utcnow()
    fired: list[AlertEvent] = []
    for rule in db.query(AlertRule).filter(AlertRule.enabled.is_(True)).all():
        since = now - timedelta(minutes=rule.window_minutes or 5)
        if rule.metric == "query_errors":
            value = (
                db.query(func.count(QueryLog.id))
                .filter(QueryLog.created_at >= since, QueryLog.source_count == 0)
                .scalar()
                or 0
            )
        elif rule.metric == "avg_latency":
            value = (
                db.query(func.avg(QueryLog.latency_ms))
                .filter(QueryLog.created_at >= since)
                .scalar()
                or 0
            )
        elif rule.metric == "cost":
            value = float(
                db.query(func.sum(UsageRecord.cost))
                .filter(UsageRecord.created_at >= since)
                .scalar()
                or 0
            )
        else:
            continue
        hit = (
            value > rule.threshold if rule.operator == ">"
            else value >= rule.threshold if rule.operator == ">="
            else value < rule.threshold if rule.operator == "<"
            else value <= rule.threshold
        )
        if not hit:
            continue
        recent = (
            db.query(AlertEvent)
            .filter(
                AlertEvent.rule_id == rule.id,
                AlertEvent.created_at >= now - timedelta(minutes=rule.window_minutes or 5),
            )
            .first()
        )
        if recent:
            continue
        event = AlertEvent(
            rule_id=rule.id,
            workspace_id=rule.workspace_id,
            value=float(value),
            message=f"{rule.name} 触发：{rule.metric} {rule.operator} {rule.threshold}，当前 {value:.2f}",
        )
        db.add(event)
        fired.append(event)
    db.commit()
    return fired
