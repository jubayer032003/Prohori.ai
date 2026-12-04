from prohori.adapters.persistence.seed import DEPENDENCIES, SERVICES


def test_seed_contains_exactly_eight_unique_documented_services() -> None:
    service_ids = [row[0] for row in SERVICES]
    assert len(service_ids) == 8
    assert len(set(service_ids)) == 8
    assert set(service_ids) == {
        "gateway-edge",
        "payments-api",
        "ledger-service",
        "settlement-service",
        "kyc-service",
        "notification-service",
        "fx-rates-service",
        "fx-rates-cache",
    }


def test_seed_relationships_only_reference_known_services() -> None:
    known = {row[0] for row in SERVICES}
    referenced = {service_id for row in DEPENDENCIES for service_id in row[:2]}
    assert referenced <= known
    assert len(DEPENDENCIES) == len(set(DEPENDENCIES))
