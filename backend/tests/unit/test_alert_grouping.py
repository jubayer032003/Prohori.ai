from datetime import UTC, datetime, timedelta

from prohori.domain.alert_grouping import ConfirmedAlert, group_confirmed_alerts


def test_alert_groups_require_shared_cause_exact_dependency_and_short_onset_window():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    inputs = [
        ConfirmedAlert("primary", "payments", start, "SEV-1", "same", "ledger", ("log",)),
        ConfirmedAlert("caller", "edge", start, "SEV-2", "same", "ledger", ("trace",)),
        ConfirmedAlert("separate", "other", start, "SEV-1", "different", "ledger", ("other",)),
        ConfirmedAlert("unchecked", "unknown", start, "SEV-1", "same", "ledger", ("unknown",)),
        ConfirmedAlert(
            "late", "edge", start + timedelta(minutes=2), "SEV-2", "same", "ledger", ("late",)
        ),
    ]
    dependencies = [
        ("edge", "payments", "checkout"),
        ("payments", "ledger", "write"),
        ("other", "ledger", "write"),
    ]
    groups = group_confirmed_alerts(inputs, dependencies)
    assert len(groups) == 1
    assert groups[0]["primary"] == "primary"
    assert {item["incident"]: item["evidence"] for item in groups[0]["members"]} == {
        "primary": ("log",),
        "caller": ("trace",),
    }
