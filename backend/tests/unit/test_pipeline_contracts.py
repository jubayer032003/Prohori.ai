from prohori.application.pipeline import PipelineStage, StageStatus


def test_eight_stage_pipeline_is_complete_and_ordered() -> None:
    assert list(PipelineStage) == [
        PipelineStage.COLLECT,
        PipelineStage.OBSERVE,
        PipelineStage.CORRELATE,
        PipelineStage.ATTRIBUTE,
        PipelineStage.DECIDE,
        PipelineStage.REMEDIATE,
        PipelineStage.VERIFY,
        PipelineStage.LEARN,
    ]


def test_stage_results_cannot_imply_only_success() -> None:
    assert {
        StageStatus.SUCCEEDED,
        StageStatus.EARLY_TERMINATION,
        StageStatus.INSUFFICIENT_EVIDENCE,
        StageStatus.HUMAN_REVIEW_REQUIRED,
        StageStatus.RETRYABLE_FAILURE,
        StageStatus.TERMINAL_FAILURE,
    } == set(StageStatus)
