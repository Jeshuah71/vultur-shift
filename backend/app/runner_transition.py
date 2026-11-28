"""Execute one controlled Boolean transition with write-ahead recovery."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

import httpx

from app.config import Settings
from app.controlled_bank_adapter import ControlledBankAdapter
from app.experiment_models import TransitionEvidence
from app.http_assertion_engine import HttpAssertionEngine
from app.recovery_models import MutationIntent
from app.recovery_state import value_digest
from app.recovery_store import RecoveryJournalStore
from app.restoration_contracts import RestorationObservation
from app.runner_contracts import RunnerChange, RunnerContext
from app.runner_coordination import RunnerCoordinator
from app.safety_guard import EnvironmentSafetyGuard
from app.safety_models import SafetyDecision
from app.scenario_assertions import (
    JsonValueAssertion,
    ResponseExpectations,
    StatusAssertion,
)
from app.scenario_http import HttpOperation
from app.scenario_steps import ConfigurationStep
from app.snapshot_models import SnapshotValue
from app.state_generator import ConfigurationState


class TransitionError(Exception):
    """Fixed errors; recovery obligations remain in the journal."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class TransitionExecution:
    evidence: TransitionEvidence
    code: str


class RunnerTransitionService:
    def __init__(
        self,
        *,
        coordinator: RunnerCoordinator,
        journal: RecoveryJournalStore,
        adapter: ControlledBankAdapter,
        guard: EnvironmentSafetyGuard,
        settings: Settings,
        http: HttpAssertionEngine,
    ):
        if (
            type(coordinator) is not RunnerCoordinator
            or type(journal) is not RecoveryJournalStore
            or type(adapter) is not ControlledBankAdapter
            or type(guard) is not EnvironmentSafetyGuard
            or type(http) is not HttpAssertionEngine
            or type(settings) is not Settings
            or guard._evidence_mode != "controlled"
            or not isinstance(http._transport, httpx.ASGITransport)
            or getattr(getattr(http._transport.app, "state", None), "bank", None)
            is not adapter._store
            or coordinator._journal is not journal
            or coordinator._registry is not guard._registry
            or adapter._registry is not guard._registry
            or http._registry is not guard._registry
        ):
            raise TransitionError("invalid_transition_dependencies")
        self.coordinator, self.journal, self.adapter = coordinator, journal, adapter
        self.guard, self.settings, self.http = guard, settings, http
        self.on_attempt = lambda step_id: None

    def authorize(self, context: RunnerContext) -> None:
        self.coordinator.require_execution(context)
        if (
            getattr(getattr(self.http._transport.app, "state", None), "bank", None)
            is not self.adapter._store
        ):
            raise TransitionError("invalid_transition_dependencies")
        try:
            decision = self.guard.check(
                self.settings, context.scope, context.scenario.target.target_id
            )
            if type(decision) is not SafetyDecision or not decision.allowed:
                raise ValueError("Denied")
        except Exception:
            raise TransitionError("authorization_denied") from None

    def _append(self, context, kind, **fields):
        history = self.coordinator.require_execution(context)
        try:
            self.journal.append(
                context.experiment_id,
                uuid4(),
                kind,
                expected_scope=context.scope,
                expected_target_id=context.scenario.target.target_id,
                expected_last_position=history.view.last_position,
                **fields,
            )
        except Exception:
            raise TransitionError("journal_failed") from None

    def _read(self, context, values):
        started = datetime.now(timezone.utc)
        raw = self.adapter.read(
            context.scope, context.scenario.target.target_id, tuple(values)
        )
        completed = datetime.now(timezone.utc)
        observed = RestorationObservation.model_validate(
            raw.model_dump(warnings="error")
        )
        if (
            observed.scope != context.scope
            or observed.target_id != context.scenario.target.target_id
            or not started <= observed.observed_at <= completed
            or tuple(f.feature_id for f in observed.features) != tuple(values)
            or any(f.enabled is not values[f.feature_id] for f in observed.features)
        ):
            raise TransitionError("observation_failed")
        return observed

    async def execute(
        self, context: RunnerContext, sequence: int
    ) -> TransitionExecution:
        context = RunnerContext.model_validate(context)
        self.authorize(context)
        steps = context.scenario.program.steps
        if type(sequence) is not int or not 1 <= sequence <= len(steps):
            raise TransitionError("invalid_transition")
        step = steps[sequence - 1]
        if not isinstance(step, ConfigurationStep):
            raise TransitionError("invalid_transition")
        values = dict(context.scenario.baseline.configuration.to_state().assignments)
        previous_count = 0
        for earlier in steps[: sequence - 1]:
            if isinstance(earlier, ConfigurationStep):
                values[earlier.change.flag_id] = earlier.change.new_value
                previous_count += 1
        history = self.coordinator.require_execution(context)
        if len(history.view.operations) != previous_count or any(
            p.status != "confirmed" for p in history.view.operations
        ):
            raise TransitionError("invalid_transition_order")
        source = ConfigurationState(tuple(values.items())).state_id
        self._read(context, values)
        mapping = self.adapter._flags[step.change.flag_id]
        change = RunnerChange(
            change=step.change, feature_state_id=mapping.feature_state_id
        )
        operation_id = uuid4()
        before = SnapshotValue(kind="boolean", value=step.change.previous_value)
        after = SnapshotValue(kind="boolean", value=step.change.new_value)
        intent = MutationIntent(
            operation_id=operation_id,
            feature_id=step.change.flag_id,
            feature_state_id=mapping.feature_state_id,
            field_name="enabled",
            expected_before_digest=value_digest(before),
            intended_after_digest=value_digest(after),
        )
        self._append(context, "mutation_intended", intent=intent)
        self._append(context, "mutation_attempted", operation_id=operation_id)
        # Authorization may expire during reads/journal I/O. Recheck at use time.
        try:
            self.authorize(context)
        except Exception:
            self._append(
                context,
                "mutation_failed",
                operation_id=operation_id,
                reason="external_failure",
            )
            raise
        values[step.change.flag_id] = step.change.new_value
        target = ConfigurationState(tuple(values.items())).state_id
        fields = dict(
            step_id=step.step_id,
            sequence=sequence,
            operation_id=operation_id,
            source_state_id=source,
            target_state_id=target,
            flag_id=step.change.flag_id,
            previous_value=step.change.previous_value,
            new_value=step.change.new_value,
        )
        try:
            self.on_attempt(step.step_id)
            self.adapter.apply_change(
                context.scope, context.scenario.target.target_id, change
            )
            self._read(context, values)
            assertions = [StatusAssertion(assertion_id="status", expected=200)]
            assertions.extend(
                JsonValueAssertion(
                    assertion_id=f"flag-{identifier}",
                    path=("flags", self.adapter._flags[identifier].name),
                    expected=value,
                )
                for identifier, value in values.items()
            )
            observation = HttpOperation(
                operation_id=step.step_id,
                method="GET",
                path=context.scenario.target.registration.observation.path,
                expectations=ResponseExpectations(assertions=tuple(assertions)),
            )
            execution = await self.http.execute(
                observation, context.scenario.target, require_json=True
            )
            if execution.result.status != "completed":
                raise TransitionError("observation_failed")
        except BaseException as error:
            # Even cancellation can follow a committed write. Never retry here.
            self._append(
                context,
                "mutation_unknown",
                operation_id=operation_id,
                reason="outcome_unknown",
            )
            if not isinstance(error, Exception):
                raise
            code = (
                "observation_failed"
                if isinstance(error, TransitionError)
                else "outcome_unknown"
            )
            return TransitionExecution(
                TransitionEvidence(**fields, status="uncertain", observation="unknown"),
                code,
            )
        # Confirmation requires fresh control AND application observations.
        # If this append fails, the durable attempted record still requires recovery.
        self._append(
            context,
            "mutation_confirmed",
            operation_id=operation_id,
            observed_digest=value_digest(after),
        )
        return TransitionExecution(
            # Configuration confirmation is not a business-invariant verdict.
            TransitionEvidence(**fields, status="confirmed", observation="unknown"),
            "completed",
        )
