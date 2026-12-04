# Platform alerts

Section 14B defines these three alert conditions. See the [runbooks](operational-runbooks.md)
and executable [rules](../infrastructure/prometheus/platform.rules.yml).

| Rule | Source and window | Firing | Recovery |
|---|---|---|---|
| ProhoriPageBurn | Latest live workload evaluator, under five minutes old | Either configured page tier crosses its paired-window decision | A fresh healthy decision replaces the triggering decision, or that decision expires |
| ProhoriWorkerStalledOrActionQueueOld | Worker heartbeat and oldest actionable Saga age | Heartbeat older than or absent for 45 seconds, or an eligible action is waiting over 120 seconds | Heartbeat returns and the action backlog falls below the threshold |
| ProhoriControllerRevertedAction | Current simulator state and matching applied Saga revision | Independent controller reversion with recorded provenance changes the applied revision | The simulator controller converges to the intended revision |

The health endpoint and frontend show Prometheus firing state and timestamps. The current
deployment does not ship an external alert notifier. Workload notifications keep using the
existing durable local inbox. Promtool validates firing and recovery for all three expressions.
