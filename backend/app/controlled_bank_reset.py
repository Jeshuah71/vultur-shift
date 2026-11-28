"""Conditional fresh-fixture reset; never resets a used Bank instance."""

from app.controlled_bank_adapter import ControlledBankAdapter
from app.runner_contracts import ResetAcknowledgment
from app.scenario_baseline import ScenarioBaseline, ScenarioTarget


class ControlledBankReset:
    def __init__(self, adapter: ControlledBankAdapter):
        if type(adapter) is not ControlledBankAdapter:
            raise ValueError("A controlled Bank adapter is required")
        self.adapter = adapter

    async def reset(
        self, target: ScenarioTarget, baseline: ScenarioBaseline
    ) -> ResetAcknowledgment:
        try:
            target = ScenarioTarget.model_validate(target)
            baseline = ScenarioBaseline.model_validate(baseline)
            self.adapter._require_binding(self.adapter._scope, target.target_id)
            if (
                target.model_dump_json() != self.adapter._target.model_dump_json()
                or baseline.fixture_id != "bank-v1"
                or tuple(a.flag_id for a in baseline.configuration.assignments)
                != tuple(sorted(self.adapter._flags))
                or any(a.value for a in baseline.configuration.assignments)
            ):
                return ResetAcknowledgment(outcome="rejected")
            self.adapter._store.reset_if_pristine()
        except Exception:
            return ResetAcknowledgment(outcome="unknown")
        return ResetAcknowledgment(outcome="acknowledged")
