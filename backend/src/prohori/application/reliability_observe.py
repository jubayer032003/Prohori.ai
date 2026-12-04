from prohori.application.pipeline.contracts import StageContext, StageResult, StageStatus
from prohori.application.reliability import ReliabilityService
from prohori.domain.entities.models import EvidenceReference


class ObserveReliability:
    def __init__(self, service: ReliabilityService) -> None:
        self.service = service

    async def execute(self, context: StageContext, payload: dict) -> StageResult:
        service = payload.get("service")
        if not isinstance(service, str) or not service:
            return StageResult(StageStatus.TERMINAL_FAILURE, "service identity required", None)
        try:
            result = await self.service.evaluate_configured(
                service,
                end=context.started_at,
                replay=payload.get("replay"),
                route=payload.get("route"),
            )
        except (ValueError, LookupError) as exc:
            return StageResult(StageStatus.TERMINAL_FAILURE, str(exc), None)
        return self.from_evaluation(result)

    @staticmethod
    def from_evaluation(result: dict) -> StageResult:
        state = result["window"]["state"]
        detection = result["detection"]
        status = StageStatus.INSUFFICIENT_EVIDENCE
        reason = state
        if state == "valid":
            status = StageStatus.SUCCEEDED if detection else StageStatus.EARLY_TERMINATION
            reason = detection["condition"] if detection else "no_actionable_condition"
        return StageResult(
            status,
            reason,
            result,
            evidence=tuple(
                EvidenceReference(identity, "reliability", f"/api/v1/evidence/{identity}")
                for identity in result["evidence_ids"]
            ),
            gaps=tuple(result["window"]["gaps"]),
        )
