# Platform availability objective

R13 requires a platform-owned SLO. The specification supplies no numerical platform
availability target or window. The development policy uses a 99.9% configurable objective
and a rolling one-hour view. An independent blackbox probe calls HAProxy readiness every
ten seconds. A reachable server returning a successful readiness result contributes a
good sample. A failed readiness probe counts as a bad sample. Missing samples lower
coverage. Incomplete history keeps the error-budget value unavailable.

The API and console show observed success ratio, eligible samples, coverage and budget
state. Budget burn divides the observed failure fraction by the objective's allowed
failure fraction. Values based on partial coverage are provisional. Workload SLO
evaluations and synthetic traffic use separate telemetry and do not count toward this SLI.
