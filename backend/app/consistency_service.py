"""Controlled multi-instance service composing the existing F29–F32 lifecycle."""

import asyncio
from uuid import uuid4

from app.consistency_models import ConsistencyReport, ConsistencyRequest
from app.consistency_observer import ConsistencyObserver
from app.experiment_manifests import IntelligenceError
from app.remote_config_testing import RemoteCandidate, RemoteConfigService

CANDIDATES = {
    "credit_limit": RemoteCandidate(kind="integer", value=2000),
    "policy_label": RemoteCandidate(kind="string", value="relaxed"),
    "lab_switch": RemoteCandidate(kind="boolean", value=True),
}


class ConsistencyService:
    def __init__(self, lab):
        self.lab = lab

    async def run(self, request: ConsistencyRequest):
        request = ConsistencyRequest.model_validate(request)
        if not self.lab._busy.acquire(blocking=False):
            raise IntelligenceError("experiment_busy")
        observer = ConsistencyObserver(
            self.lab, request, CANDIDATES[request.feature].to_snapshot()
        )
        report_id = uuid4()
        try:
            case = await RemoteConfigService(self.lab)._case(
                request.feature, CANDIDATES[request.feature], observer=observer
            )
            if observer.adapter is None:
                raise IntelligenceError("consistency_not_started")
            observer.control_outcome, observer.control_code = case.outcome, case.code
            if case.outcome != "matched" or case.code != "completed":
                observer.outcome, observer.stop_reason = "uncertain", "error"
            report = observer.report(report_id, case.experiment_id)
            self.lab.intelligence.save_artifact(report_id, "consistency", report)
            return report
        except asyncio.CancelledError:
            observer.outcome, observer.stop_reason = "cancelled", "cancelled"
            if observer.adapter is not None:
                report = observer.report(report_id, observer.adapter.identifier)
                self.lab.intelligence.save_artifact(report_id, "consistency", report)
            raise
        finally:
            self.lab._busy.release()

    def get(self, identifier):
        return self.lab.intelligence.get_artifact(
            identifier, "consistency", ConsistencyReport
        )

    def list(self, *, limit=20, after=None):
        from contextlib import closing
        from uuid import UUID

        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("invalid_page")
        if after is not None and (type(after) is not UUID or after.int == 0):
            raise ValueError("invalid_cursor")
        with closing(self.lab.snapshots._connect()) as db:
            rows = db.execute(
                "SELECT record_id FROM intelligence_artifacts_v1 WHERE "
                "kind='consistency' AND record_id>? ORDER BY record_id LIMIT ?",
                (str(after) if after else "", limit + 1),
            ).fetchall()
        return {
            "records": [self.get(UUID(row[0])) for row in rows[:limit]],
            "next_after": rows[limit - 1][0] if len(rows) > limit else None,
        }
