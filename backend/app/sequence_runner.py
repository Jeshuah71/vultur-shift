"""Controlled ordered execution; live Management API writes remain unsupported."""

import asyncio
from datetime import datetime, timezone
from time import monotonic
from uuid import uuid4

from app.bank_observation_projection import project_bank_observation
from app.controlled_bank_reset import ControlledBankReset
from app.controlled_snapshot_capture import ControlledSnapshotCapture
from app.experiment_models import (
    ChronologyEvent,
    ExperimentRecord,
    HttpEvidence,
    TransitionEvidence,
    evidence_fingerprint,
)
from app.invariant_engine import (
    baseline_observation_operation,
    evaluate_scenario_invariants,
)
from app.invariant_evidence import InvariantOperationEvidence
from app.restoration_service import RestorationService
from app.runner_contracts import RunnerContext
from app.runner_preparation import prepare_run
from app.runner_transition import RunnerTransitionService, TransitionError
from app.scenario_http import HttpOperation
from app.scenario_steps import ConfigurationStep
from app.state_generator import ConfigurationState

MAX_RUN_SECONDS = 60
MAX_DRAIN_SECONDS = 15


class ControlledSequenceRunner:
    """Compose F13–F15 and F29–F32 without replacing their safety rules."""

    def __init__(
        self,
        *,
        transitions: RunnerTransitionService,
        capture: ControlledSnapshotCapture,
        restoration: RestorationService,
    ):
        if (
            type(transitions) is not RunnerTransitionService
            or type(capture) is not ControlledSnapshotCapture
            or type(restoration) is not RestorationService
            or capture._adapter is not transitions.adapter
            or capture._store is not restoration._snapshots
            or restoration._journal is not transitions.journal
            or restoration._adapter is not transitions.adapter
            or restoration._guard is not transitions.guard
            or restoration._registry is not transitions.coordinator._registry
        ):
            raise ValueError("Invalid controlled runner dependencies")
        self.transitions, self.capture, self.restoration = (
            transitions,
            capture,
            restoration,
        )
        self.reset = ControlledBankReset(transitions.adapter)
        self._pending = None
        self._quiescent = True

    async def _request(self, operation, target):
        # ASGI handler threads can outlive cancellation of their awaiting task.
        # Shield and drain the actual request before restoring configuration.
        task = asyncio.create_task(
            self.transitions.http.execute(operation, target, require_json=True)
        )
        self._pending = task
        try:
            result = await asyncio.shield(task)
            if (
                operation.method == "POST"
                and result.result.request_outcome == "unknown"
            ):
                # F14 can time out while an ASGI worker thread is still running.
                # Task completion alone cannot prove that a mutating handler
                # has stopped. Retain reservation for explicit recovery.
                self._quiescent = False
            return result
        except asyncio.CancelledError:
            try:
                async with asyncio.timeout(MAX_DRAIN_SECONDS):
                    result = await asyncio.shield(task)
                    if (
                        operation.method == "POST"
                        and result.result.request_outcome == "unknown"
                    ):
                        self._quiescent = False
            except BaseException:
                self._quiescent = False
            raise
        except Exception:
            if operation.method == "POST":
                self._quiescent = False
            raise
        finally:
            if task.done():
                self._pending = None

    async def run(self, context: RunnerContext) -> ExperimentRecord:
        context = RunnerContext.model_validate(context)
        scenario = context.scenario
        started_at, started = datetime.now(timezone.utc), monotonic()
        chronology, transitions, http_results = [], [], []
        evidence, baseline_evidence = {}, None
        initial = scenario.baseline.configuration.to_state()
        values = dict(initial.assignments)
        baseline_hash = final_hash = final_state = None
        baseline_verified = final_verified = program_completed = workload_completed = (
            False
        )
        execution, code, recovery, application_reset = (
            "failed",
            "internal_error",
            "not_required",
            "not_performed",
        )
        cancelled = False

        def event(kind, step_id=None):
            chronology.append(
                ChronologyEvent(
                    sequence=len(chronology) + 1,
                    kind=kind,
                    step_id=step_id,
                    elapsed_seconds=monotonic() - started,
                )
            )

        event("run_started")
        self.transitions.on_attempt = lambda step_id: event(
            "transition_attempted", step_id
        )
        workload = [
            step for step in scenario.program.steps if isinstance(step, HttpOperation)
        ]
        try:
            # Snapshot capture is read-only. No live compatibility provider is used.
            snapshot = self.capture.capture(
                context.scope, scenario.target.target_id, tuple(values)
            )
            event("snapshot_saved")
            # Initial controlled mode intentionally supports fresh all-false Bank
            # fixtures only. General baseline mutation needs its own journaled plan.
            if any(values.values()) or any(
                feature.enabled for feature in snapshot.features
            ):
                raise TransitionError("baseline_failed")
            # Creation can commit before its readback fails. From this boundary
            # onward, unavailable journal discovery is an unresolved obligation.
            recovery = "pending"
            prepare_run(
                context,
                snapshot,
                snapshots=self.capture._store,
                journal=self.transitions.journal,
                registry=self.transitions.coordinator._registry,
            )
            recovery = "pending"
            event("journal_prepared")
            async with asyncio.timeout(MAX_RUN_SECONDS):
                with self.transitions.coordinator.execution(context):
                    self.transitions.authorize(context)
                    reset = await self.reset.reset(scenario.target, scenario.baseline)
                    if reset.outcome != "acknowledged":
                        application_reset = (
                            "unknown" if reset.outcome == "unknown" else "failed"
                        )
                        raise TransitionError("baseline_failed")
                    baseline_op = baseline_observation_operation(scenario)
                    observed = await self._request(baseline_op, scenario.target)
                    if observed.result.status != "completed":
                        application_reset = "failed"
                        raise TransitionError("baseline_failed")
                    facts = project_bank_observation(observed.document)
                    baseline_evidence = InvariantOperationEvidence(
                        baseline_op, observed, 0
                    )
                    baseline_hash = evidence_fingerprint(
                        {
                            "facts": facts.model_dump(mode="json"),
                            "flags": observed.document["flags"],
                        }
                    )
                    baseline_verified, application_reset = True, "verified"
                    event("baseline_verified")
                    any_assertion_failed = False
                    for index, step in enumerate(scenario.program.steps, 1):
                        self.transitions.coordinator.require_execution(context)
                        self.transitions.authorize(context)
                        if isinstance(step, ConfigurationStep):
                            event("transition_started", step.step_id)
                            result = await self.transitions.execute(context, index)
                            # Effective flag observation is not business integrity.
                            transitions.append(
                                result.evidence.model_copy(
                                    update={"observation": "unknown"}
                                )
                            )
                            event(
                                "transition_confirmed"
                                if result.evidence.status == "confirmed"
                                else "transition_uncertain",
                                step.step_id,
                            )
                            if result.code != "completed":
                                raise TransitionError(result.code)
                            values[step.change.flag_id] = step.change.new_value
                        else:
                            observed = await self._request(step, scenario.target)
                            evidence[step.operation_id] = InvariantOperationEvidence(
                                step, observed, index
                            )
                            result = observed.result
                            http_results.append(
                                HttpEvidence(
                                    operation_id=step.operation_id,
                                    sequence=index,
                                    status=result.status,
                                    code=result.code,
                                    request_outcome=result.request_outcome,
                                    status_code=result.status_code,
                                    duration_seconds=result.duration_seconds,
                                    failed_assertion_ids=tuple(
                                        a.assertion_id
                                        for a in result.assertions
                                        if not a.passed
                                    ),
                                )
                            )
                            event(
                                "http_completed"
                                if result.status == "completed"
                                else "http_failed",
                                step.operation_id,
                            )
                            if result.status not in {"completed", "assertion_failed"}:
                                raise TransitionError(
                                    "outcome_unknown"
                                    if result.request_outcome == "unknown"
                                    else "http_failed"
                                )
                            any_assertion_failed |= result.status == "assertion_failed"
                    program_completed = workload_completed = True
                    # Fresh final observation is separate from write acknowledgments.
                    self.transitions._read(context, values)
                    final_op = HttpOperation(
                        operation_id="verify-final",
                        method="GET",
                        path=scenario.target.registration.observation.path,
                        expectations=baseline_op.expectations.model_copy(
                            update={"assertions": ()}
                        ),
                        purpose="setup",
                    )
                    final = await self._request(final_op, scenario.target)
                    if (
                        final.result.status != "completed"
                        or type(final.document) is not dict
                        or any(
                            final.document.get("flags", {}).get(
                                self.transitions.adapter._flags[k].name
                            )
                            is not v
                            for k, v in values.items()
                        )
                    ):
                        raise TransitionError("observation_failed")
                    final_hash = evidence_fingerprint(
                        project_bank_observation(final.document).model_dump(mode="json")
                    )
                    final_state, final_verified = (
                        ConfigurationState(tuple(values.items())).state_id,
                        True,
                    )
                    invariants = evaluate_scenario_invariants(
                        scenario, evidence=evidence, baseline_evidence=baseline_evidence
                    )
                    event("invariants_evaluated")
                    execution, code = "completed", "completed"
                    if any_assertion_failed:
                        execution, code = "failed", "http_failed"
                    if any(item.outcome != "passed" for item in invariants):
                        execution, code = "failed", "invariant_failed"
                    # Attribute business results only to the final configuration
                    # after the workload, never automatically to every prefix edge.
                    if (
                        transitions
                        and transitions[-1].status == "confirmed"
                        and invariants
                        and all(
                            index > transitions[-1].sequence
                            for index, step in enumerate(scenario.program.steps, 1)
                            if isinstance(step, HttpOperation)
                        )
                    ):
                        outcome = (
                            "unknown"
                            if any(i.outcome == "unevaluable" for i in invariants)
                            else (
                                "failed"
                                if any_assertion_failed
                                or any(i.outcome == "violated" for i in invariants)
                                else "passed"
                            )
                        )
                        transitions[-1] = transitions[-1].model_copy(
                            update={"observation": outcome}
                        )
        except asyncio.CancelledError:
            cancelled, execution, code = True, "cancelled", "cancelled"
            event("execution_cancelled")
        except TimeoutError:
            execution, code = "unknown", "outcome_unknown"
            event("execution_failed")
        except Exception as error:
            safe = {
                "authorization_denied",
                "baseline_failed",
                "configuration_conflict",
                "conditional_write_unsupported",
                "observation_failed",
                "http_failed",
                "invariant_failed",
                "outcome_unknown",
                "journal_failed",
            }
            reason = getattr(error, "code", "internal_error")
            if reason == "journal_preparation_failed":
                reason = "journal_failed"
            code = reason if reason in safe else "internal_error"
            execution = "unknown" if code == "outcome_unknown" else "failed"
            event("execution_failed")

        # Evaluate partial evidence honestly; missing responses remain unevaluable.
        invariants = evaluate_scenario_invariants(
            scenario, evidence=evidence, baseline_evidence=baseline_evidence
        )
        try:
            history = self.transitions.journal.get(
                context.experiment_id,
                expected_scope=context.scope,
                expected_target_id=scenario.target.target_id,
            )
        except Exception:
            history = None
        if history is not None:
            # Preserve an attempted edge even if confirmation persistence failed.
            known = {item.operation_id for item in transitions}
            current = dict(initial.assignments)
            config_steps = [
                (i, s)
                for i, s in enumerate(scenario.program.steps, 1)
                if isinstance(s, ConfigurationStep)
            ]
            for (sequence, step), progress in zip(
                config_steps, history.view.operations
            ):
                source = ConfigurationState(tuple(current.items())).state_id
                current[step.change.flag_id] = step.change.new_value
                if progress.intent.operation_id not in known and progress.status in {
                    "attempted",
                    "unknown",
                    "confirmed",
                }:
                    transitions.append(
                        TransitionEvidence(
                            step_id=step.step_id,
                            sequence=sequence,
                            operation_id=progress.intent.operation_id,
                            source_state_id=source,
                            target_state_id=ConfigurationState(
                                tuple(current.items())
                            ).state_id,
                            flag_id=step.change.flag_id,
                            previous_value=step.change.previous_value,
                            new_value=step.change.new_value,
                            status="uncertain",
                            observation="unknown",
                        )
                    )
            transitions.sort(key=lambda item: item.sequence)
            event("recovery_requested")
            if not self._quiescent:
                recovery = "manual_required"
                # Retain reservation while an application handler may still run.
                if history.view.lifecycle in {
                    "prepared",
                    "running",
                    "recovery_required",
                }:
                    try:
                        self.transitions.journal.append(
                            context.experiment_id,
                            uuid4(),
                            "manual_required",
                            expected_scope=context.scope,
                            expected_target_id=scenario.target.target_id,
                            expected_last_position=history.view.last_position,
                            reason="operator_required",
                        )
                    except Exception:
                        recovery = "incomplete"
            else:
                # Outside execution context: F31 now owns the same sidecar lock.
                result = self.restoration.restore(
                    self.transitions.settings,
                    context.experiment_id,
                    scope=context.scope,
                    target_id=scenario.target.target_id,
                )
                recovery = result.status
            event("restoration_completed")
        elif recovery == "pending":
            recovery = "incomplete"
        event("run_finished")
        record = ExperimentRecord(
            experiment_id=context.experiment_id,
            scenario_id=scenario.scenario_id,
            target_id=scenario.target.target_id,
            scope_fingerprint=evidence_fingerprint(
                context.scope.model_dump(mode="json")
            ),
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            flag_ids=tuple(values),
            initial_state_id=initial.state_id,
            final_state_id=final_state,
            baseline_verified=baseline_verified,
            baseline_fingerprint=baseline_hash,
            workload_fingerprint=evidence_fingerprint(
                [
                    s.model_dump(
                        mode="json",
                        include={"method", "path", "body_fields", "evaluation"},
                    )
                    for s in workload
                ]
            ),
            assertion_spec_fingerprint=evidence_fingerprint(
                [s.expectations.model_dump(mode="json") for s in workload]
            ),
            invariant_spec_fingerprint=evidence_fingerprint(
                [i.model_dump(mode="json") for i in scenario.invariants]
            ),
            workload_completed=workload_completed,
            program_completed=program_completed,
            final_configuration_verified=final_verified,
            final_business_fingerprint=final_hash,
            execution=execution,
            code=code,
            recovery=recovery,
            application_reset=application_reset,
            transitions=tuple(transitions),
            http_results=tuple(http_results),
            invariants=invariants,
            chronology=tuple(chronology),
        )
        # Caller persists the safe record, including cancelled outcomes, before
        # propagating cancellation. Raw decoded documents are never returned.
        self.cancelled = cancelled
        return record
