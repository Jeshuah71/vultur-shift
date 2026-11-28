"""Server-owned path planning, fresh isolated validation and read-only export."""

from uuid import UUID, uuid5

from app.experiment_lab import ControlledExperimentLab
from app.experiment_manifests import IntelligenceError
from app.experiment_models import evidence_fingerprint
from app.fault_intelligence import FaultIntelligenceService
from app.release_export import render_release_plan
from app.release_planning import (
    ReleasePath,
    assess_path_risk,
    plan_candidate,
    revalidate_path,
)
from app.scenario_http import HttpOperation
from app.scenario_steps import ConfigurationStep


class ReleasePlanningService:
    def __init__(self, lab: ControlledExperimentLab):
        self.lab = lab
        self.faults = FaultIntelligenceService(lab)

    def records(self, identifiers, *, include_validation=False):
        if (
            type(identifiers) not in (list, tuple)
            or not 1 <= len(identifiers) <= (65 if include_validation else 64)
            or len(set(identifiers)) != len(identifiers)
        ):
            raise IntelligenceError("invalid_release_evidence_selection")
        return tuple(self.lab.history.get(identifier) for identifier in identifiers)

    def plan(self, identifiers, initial_state_id: str, target_state_id: str):
        records = self.records(identifiers)
        plan = plan_candidate(records, initial_state_id, target_state_id)
        self.lab.intelligence.save_artifact(plan.plan_id, "release_plan", plan)
        return plan

    def get(self, identifier: UUID) -> ReleasePath:
        return self.lab.intelligence.get_artifact(
            identifier, "release_plan", ReleasePath
        )

    def risk(self, identifier: UUID):
        plan = self.get(identifier)
        return assess_path_risk(
            plan,
            self.records(
                plan.evidence_ids,
                include_validation=plan.validation_experiment_id is not None,
            ),
        )

    async def validate(self, identifier: UUID):
        plan = self.get(identifier)
        if plan.status in {"validated", "validation_failed"}:
            # This returns the existing immutable validation, not another run.
            return plan
        records = self.records(plan.evidence_ids)

        async def execute(candidate):
            # Resolve a private persisted declaration, never API-provided code.
            source = next(
                record
                for record in records
                if record.initial_state_id == candidate.initial_state_id
            )
            _, manifest = self.faults.source(source.experiment_id)
            declaration = manifest.scenario
            if (
                candidate.initial_state_id
                != declaration.baseline.configuration.to_state().state_id
            ):
                raise IntelligenceError("unsupported_release_baseline")
            workload = tuple(
                step
                for step in declaration.program.steps
                if isinstance(step, HttpOperation)
            )
            changes = tuple(
                ConfigurationStep(
                    step_id=f"release-config-{index}",
                    change={
                        "flag_id": step.flag_id,
                        "previous_value": step.previous_value,
                        "new_value": step.new_value,
                    },
                )
                for index, step in enumerate(candidate.steps, 1)
            )
            scenario = declaration.model_copy(
                update={
                    "program": declaration.program.model_copy(
                        update={"steps": changes + workload}
                    )
                }
            )
            child = await self.lab.run_declaration(
                scenario,
                source_experiment_id=source.experiment_id,
                purpose="path_validation",
            )
            return self.faults.verify_child(
                child, scenario, source.experiment_id, "path_validation"
            )

        verified = await revalidate_path(plan, records, execute)
        if (
            verified.plan_id == plan.plan_id
            and verified.model_dump_json() != plan.model_dump_json()
        ):
            verified = ReleasePath.model_validate(
                verified.model_copy(
                    update={
                        "plan_id": uuid5(
                            plan.plan_id,
                            evidence_fingerprint(
                                {"status": verified.status, "reason": verified.reason}
                            ),
                        ),
                        "candidate_plan_id": plan.plan_id,
                    }
                )
            )
        self.lab.intelligence.save_artifact(verified.plan_id, "release_plan", verified)
        return verified

    def export(self, identifier: UUID, format: str = "json") -> str:
        plan = self.get(identifier)
        # Missing or corrupted experiment references invalidate an export.
        # Risk validation also checks the canonical observed path chain.
        self.risk(identifier)
        # Explicit environment information comes only from a matching persisted
        # server-owned manifest, not a caller's assertion of environment identity.
        environment = None
        for evidence_id in plan.evidence_ids:
            try:
                manifest = self.lab.intelligence.get_manifest(evidence_id)
                environment = manifest.scope
                break
            except IntelligenceError:
                continue
        return render_release_plan(plan, format, environment=environment)
