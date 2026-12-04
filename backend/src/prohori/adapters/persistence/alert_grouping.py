from datetime import timedelta

from sqlalchemy import select

from prohori.adapters.persistence.models import IncidentRow, InvestigationRow, ServiceDependencyRow
from prohori.application.agent.tools import (
    ToolRefusal,
    eligible_candidate,
    fingerprint,
    scoped_signals,
    validate_claim,
)
from prohori.domain.alert_grouping import ConfirmedAlert, group_confirmed_alerts


async def recent_alert_groups(database, now) -> dict:
    async with database.session() as session:
        pairs = (
            await session.execute(
                select(IncidentRow, InvestigationRow)
                .outerjoin(InvestigationRow, IncidentRow.id == InvestigationRow.incident_id)
                .where(IncidentRow.created_at >= now - timedelta(hours=1))
                .order_by(IncidentRow.created_at.desc(), IncidentRow.id)
                .limit(101)
            )
        ).all()
        dependencies = (
            (
                await session.execute(
                    select(
                        ServiceDependencyRow.upstream_id,
                        ServiceDependencyRow.downstream_id,
                        ServiceDependencyRow.route,
                    )
                )
            )
            .tuples()
            .all()
        )
    alerts = []
    for incident, investigation in pairs[:100]:
        if not investigation or investigation.status not in {"confirmed", "corrected"}:
            continue
        report = investigation.data | {"id": investigation.id}
        review = next(
            (
                item
                for item in reversed(report.get("reviews", []))
                if item.get("action") in {"confirm", "correct"}
            ),
            None,
        )
        candidate = eligible_candidate(report, review["candidate_id"]) if review else None
        if not candidate or not candidate["change_id"]:
            continue
        try:
            claim = validate_claim(
                report, candidate["id"], candidate["evidence"], set(scoped_signals(report))
            )
        except ToolRefusal:
            continue
        change = next(
            item for item in report["correlation"]["changes"] if item["id"] == claim["change_id"]
        )
        metadata = change.get("metadata", {})
        evaluation = report["context"]["evaluation"]
        cause = fingerprint(
            (
                evaluation.get("replay"),
                change["source"],
                claim["change_id"],
                metadata.get("repository"),
                metadata.get("commit"),
                claim["object"],
                claim["fields"],
                claim["mechanism"],
            )
        )
        alerts.append(
            ConfirmedAlert(
                incident.id,
                evaluation["service"],
                incident.created_at,
                incident.severity,
                cause,
                claim["object"]["service"],
                tuple(claim["evidence_ids"]),
                evaluation.get("route"),
            )
        )
    groups = group_confirmed_alerts(alerts, [tuple(row) for row in dependencies])
    grouped = {member["incident"] for group in groups for member in group["members"]}
    confirmed = {alert.incident for alert in alerts}
    return {
        "groups": groups,
        "ungrouped": [
            {
                "incident": row.id,
                "association": "unconfirmed" if row.id not in confirmed else "separate",
            }
            for row, _ in pairs[:100]
            if row.id not in grouped
        ],
        "more": len(pairs) > 100,
    }
