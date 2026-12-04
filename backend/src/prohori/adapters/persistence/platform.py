from sqlalchemy import text

from prohori.adapters.persistence.database import Database


class PlatformStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def heartbeat(self) -> None:
        async with self.database.session() as session, session.begin():
            await session.execute(
                text("""
                INSERT INTO platform_worker_heartbeat (worker_id, observed_at)
                VALUES ('scheduler', now())
                ON CONFLICT (worker_id) DO UPDATE SET observed_at = excluded.observed_at
            """)
            )

    async def snapshot(self) -> dict:
        async with self.database.session() as session:
            result = await session.execute(
                text("""
                SELECT
                    (SELECT extract(epoch FROM observed_at)
                     FROM platform_worker_heartbeat WHERE worker_id = 'scheduler') AS heartbeat,
                    (SELECT extract(epoch FROM max(last_success))
                     FROM monitoring_cursor) AS ingested,
                    (SELECT extract(epoch FROM max(finished_at))
                     FROM monitoring_evaluation_job WHERE status = 'completed') AS evaluated,
                    (SELECT count(*) FROM monitoring_evaluation_job
                     WHERE status = 'pending') AS jobs_pending,
                    (SELECT count(*) FROM monitoring_evaluation_job
                     WHERE status = 'running') AS jobs_running,
                    (SELECT count(*) FROM monitoring_evaluation_job
                     WHERE status = 'failed') AS jobs_failed,
                    (SELECT coalesce(greatest(0, extract(epoch FROM now() - min(due_at))), 0)
                     FROM remediation_sagas WHERE status IN ('waiting_for_ci', 'waiting_for_sync')
                    ) AS action_queue_oldest_age_seconds,
                    (SELECT count(*) FROM remediation_sagas s
                     JOIN simulated_targets t ON t.id = s.target_id
                     WHERE s.data->>'applied_revision' = t.data->>'controller_reverted_revision'
                     AND t.revision <> s.data->>'applied_revision'
                    ) AS simulated_controller_reverted_actions
            """)
            )
            row = dict(result.mappings().one())
            delivery = await session.execute(
                text("""
                SELECT
                    count(*) FILTER (WHERE o.status = 'pending') AS outbox_pending,
                    count(*) FILTER (WHERE o.status = 'delivered') AS outbox_delivered,
                    count(*) FILTER (WHERE o.status = 'failed') AS outbox_failed,
                    coalesce(sum(greatest(o.attempt_count - 1, 0)), 0) AS outbox_retries,
                    coalesce(extract(epoch FROM now() - min(e.occurred_at)
                        FILTER (WHERE o.status = 'pending')), 0) AS outbox_oldest_age_seconds
                FROM transactional_outbox o
                JOIN event_store e ON e.event_id = o.id
                WHERE o.payload->>'notify_operator' = 'true'
            """)
            )
            return {**row, **dict(delivery.mappings().one())}
