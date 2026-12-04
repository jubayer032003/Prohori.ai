from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True, slots=True)
class ConfirmedAlert:
    incident: str
    service: str
    opened_at: datetime
    severity: str
    cause: str
    dependency: str
    evidence: tuple[str, ...]
    route: str | None = None


def group_confirmed_alerts(
    alerts: list[ConfirmedAlert], dependencies: list[tuple[str, str, str]]
) -> list[dict]:
    def reaches(alert: ConfirmedAlert) -> bool:
        if alert.service == alert.dependency:
            return True
        pending = [
            target
            for source, target, route in dependencies
            if source == alert.service and (alert.route is None or route == alert.route)
        ]
        seen = {alert.service}
        while pending:
            node = pending.pop()
            if node == alert.dependency:
                return True
            if node not in seen:
                seen.add(node)
                pending.extend(target for source, target, _ in dependencies if source == node)
        return False

    batches: dict[tuple[str, str], list[list[ConfirmedAlert]]] = {}
    ordered = sorted(alerts, key=lambda item: (item.opened_at, item.incident))
    for alert in ordered:
        if not reaches(alert):
            continue
        windows = batches.setdefault((alert.cause, alert.dependency), [])
        if not windows or alert.opened_at - windows[-1][0].opened_at > timedelta(minutes=1):
            windows.append([])
        windows[-1].append(alert)

    result = []
    for (_, dependency), windows in batches.items():
        for window in windows:
            if len({alert.service for alert in window}) < 2:
                continue
            primary = min(
                window,
                key=lambda alert: (
                    alert.severity,
                    alert.service != dependency,
                    alert.opened_at,
                    alert.incident,
                ),
            )
            result.append(
                {
                    "primary": primary.incident,
                    "dependency": dependency,
                    "status": "confirmed_shared_cause",
                    "members": [
                        {"incident": x.incident, "service": x.service, "evidence": x.evidence}
                        for x in window
                    ],
                }
            )
    return result
