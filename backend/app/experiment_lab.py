"""Explicitly configured disposable in-process Bank laboratory."""

import asyncio
import os
import stat
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

import httpx

from app.config import Settings
from app.controlled_bank_adapter import ControlledBankAdapter, ControlledBankFlag
from app.controlled_safety import ControlledReadProbe
from app.controlled_snapshot_capture import ControlledSnapshotCapture
from app.experiment_history import ExperimentHistoryStore
from app.experiment_manifests import IntelligenceStore, ScenarioManifest
from app.http_assertion_engine import HttpAssertionEngine
from app.recovery_store import RecoveryJournalStore
from app.restoration_service import RestorationService
from app.runner_contracts import RunnerContext
from app.runner_coordination import RunnerCoordinator
from app.runner_transition import RunnerTransitionService
from app.safety_guard import EnvironmentSafetyGuard
from app.safety_models import EnvironmentAuthorization, EnvironmentScope
from app.safety_policy import ClassifiedEnvironment, InstanceBinding, SafetyPolicy
from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_models import ScenarioDefinition
from app.scenario_validation import validate_scenario
from app.sequence_runner import ControlledSequenceRunner
from app.snapshot_store import SnapshotStore
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration

SCENARIOS = ("bank-schema-first", "bank-engine-first")
MAX_OWNED_BANKS = 64


class ExperimentLabError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class ControlledExperimentLab:
    """Only trusted setup can select storage, registry and adapters.

    Public callers select one of two fixed fixtures. No credential, URL, grant,
    arbitrary scenario, reset path or database pathname is accepted by run().
    The Bank has no listening socket: all target HTTP uses ASGI handlers.
    """

    def __init__(
        self,
        directory: Path,
        *,
        registry: TargetRegistry | None = None,
        runner_hook=None,
    ):
        if not isinstance(directory, Path):
            raise ExperimentLabError("invalid_lab_directory")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        metadata = directory.lstat()
        if (
            not stat.S_ISDIR(metadata.st_mode)
            or stat.S_ISLNK(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or metadata.st_mode & 0o077
        ):
            raise ExperimentLabError("invalid_lab_directory")
        self.directory = directory.absolute()
        self.registry = registry if registry is not None else TargetRegistry()
        if type(self.registry) is not TargetRegistry:
            raise ExperimentLabError("invalid_lab_registry")
        existing = [
            t
            for t in self.registry.list_targets()
            if t.registration.base_url == "http://127.0.0.1:8003"
        ]
        self.target = (
            existing[0]
            if existing
            else self.registry.register(
                TargetRegistration(
                    name="Controlled Bank",
                    base_url="http://127.0.0.1:8003",
                    reset={"path": "/reset"},
                    observation={"path": "/observe"},
                )
            )
        )
        if (
            self.target.registration.reset.path != "/reset"
            or self.target.registration.observation.path != "/observe"
        ):
            raise ExperimentLabError("invalid_lab_target")
        self.scope = EnvironmentScope(
            instance_id=uuid4(),
            instance_url="http://127.0.0.1:8000",
            project_id=1,
            environment_id=1,
        )
        self.flags = tuple(
            ControlledBankFlag(name=name, feature_id=i, feature_state_id=i + 100)
            for i, name in enumerate(BANK_FLAG_NAMES, 1)
        )
        self.scenarios = build_bank_scenarios(
            self.target, {f.name: f.feature_id for f in self.flags}
        )
        self.snapshots = SnapshotStore(self.directory / "experiments.sqlite3")
        self.journal = RecoveryJournalStore(self.snapshots)
        self.history = ExperimentHistoryStore(self.snapshots)
        self.intelligence = IntelligenceStore(self.snapshots)
        with closing(self.snapshots._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS controlled_bank_instances_v1 "
                "(experiment_id TEXT PRIMARY KEY)"
            )
        self._busy = Lock()
        self.runner_hook = runner_hook

    async def run(self, scenario_id: str):
        if scenario_id not in SCENARIOS:
            raise ExperimentLabError("unknown_scenario")
        scenario = self.scenarios[SCENARIOS.index(scenario_id)]
        return await self.run_declaration(scenario)

    async def run_declaration(
        self,
        scenario: ScenarioDefinition,
        *,
        source_experiment_id=None,
        purpose="original",
        experiment_id=None,
    ):
        """Execute trusted declarations; never arbitrary HTTP input."""
        scenario = validate_scenario(scenario, self.registry).scenario
        if (
            scenario.target.target_id != self.target.id
            or scenario.baseline.fixture_id != "bank-v1"
        ):
            raise ExperimentLabError("incompatible_controlled_fixture")
        if tuple(
            a.flag_id for a in scenario.baseline.configuration.assignments
        ) != tuple(f.feature_id for f in self.flags):
            raise ExperimentLabError("incompatible_controlled_selection")
        experiment_id = experiment_id or uuid4()
        ScenarioManifest(
            experiment_id=experiment_id,
            scope=self.scope,
            scenario=scenario,
            source_experiment_id=source_experiment_id,
            purpose=purpose,
        )
        if source_experiment_id is not None:
            from app.experiment_models import evidence_fingerprint

            parent = self.history.get(source_experiment_id)
            if (
                parent.target_id != self.target.id
                or parent.scope_fingerprint
                != evidence_fingerprint(self.scope.model_dump(mode="json"))
            ):
                raise ExperimentLabError("incompatible_provenance_context")
        if not self._busy.acquire(blocking=False):
            raise ExperimentLabError("experiment_busy")
        try:
            return await self._run(
                scenario,
                source_experiment_id=source_experiment_id,
                purpose=purpose,
                experiment_id=experiment_id,
            )
        finally:
            self._busy.release()

    async def _run(
        self,
        scenario,
        *,
        source_experiment_id=None,
        purpose="original",
        experiment_id=None,
    ):
        # Importing the backend never imports/starts the optional Bank runtime.
        try:
            from bank_sandbox.main import create_app
        except ImportError:
            raise ExperimentLabError("sandbox_package_unavailable") from None
        experiment_id = experiment_id or uuid4()
        manifest = ScenarioManifest(
            experiment_id=experiment_id,
            scope=self.scope,
            scenario=scenario,
            source_experiment_id=source_experiment_id,
            purpose=purpose,
        )
        # Reserve a disk-allocation slot before creating any directory. Failed
        # runs consume a slot too; no automatic deletion of recovery evidence.
        self.reserve_instance(experiment_id)
        owned = self.directory / str(experiment_id)
        owned.mkdir(mode=0o700)
        self.intelligence.save_manifest(manifest)
        application = create_app(owned / "bank.sqlite3")
        async with application.router.lifespan_context(application):
            adapter = ControlledBankAdapter(
                store=application.state.bank,
                registry=self.registry,
                target=scenario.target,
                scope=self.scope,
                flags=self.flags,
            )
            now, revision = datetime.now(timezone.utc), uuid4()
            policy = SafetyPolicy(
                revision=revision,
                instance=InstanceBinding(
                    instance_id=self.scope.instance_id,
                    instance_url=self.scope.instance_url,
                ),
                own_control_project_id=999,
                environments=(
                    ClassifiedEnvironment(scope=self.scope, role="disposable"),
                ),
                authorizations=(
                    EnvironmentAuthorization(
                        scope=self.scope,
                        target_id=self.target.id,
                        policy_revision=revision,
                        issued_at=now,
                        expires_at=now + timedelta(minutes=15),
                    ),
                ),
            )
            guard = EnvironmentSafetyGuard(
                policy,
                self.registry,
                compatibility_probe=ControlledReadProbe(adapter),
                evidence_mode="controlled",
            )
            settings = Settings(flagsmith_base_url=self.scope.instance_url)
            coordinator = RunnerCoordinator(self.snapshots, self.journal, self.registry)
            http = HttpAssertionEngine(
                self.registry, transport=httpx.ASGITransport(app=application)
            )
            transitions = RunnerTransitionService(
                coordinator=coordinator,
                journal=self.journal,
                adapter=adapter,
                guard=guard,
                settings=settings,
                http=http,
            )
            restoration = RestorationService(
                self.snapshots, self.journal, self.registry, guard, adapter
            )
            runner = ControlledSequenceRunner(
                transitions=transitions,
                capture=ControlledSnapshotCapture(self.snapshots, adapter),
                restoration=restoration,
            )
            context = RunnerContext(
                experiment_id=experiment_id, scope=self.scope, scenario=scenario
            )
            if self.runner_hook is not None:
                self.runner_hook(runner, context)
            record = await runner.run(context)
            record = type(record).model_validate(
                record.model_copy(
                    update={
                        "declaration_fingerprint": manifest.fingerprint,
                        "source_experiment_id": source_experiment_id,
                        "purpose": purpose,
                    }
                )
            )
            # Persist safe classifications/digests only, including cancellations.
            self.history.save(record)
            if runner.cancelled:
                raise asyncio.CancelledError()
            return record

    def reserve_instance(self, identifier):
        """Trusted allocation shared by Bank and typed controlled instances."""
        from uuid import UUID

        if type(identifier) is not UUID or identifier.int == 0:
            raise ExperimentLabError("invalid_instance_identity")
        with closing(self.snapshots._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if (
                db.execute(
                    "SELECT COUNT(*) FROM controlled_bank_instances_v1"
                ).fetchone()[0]
                >= MAX_OWNED_BANKS
            ):
                raise ExperimentLabError("lab_capacity_exceeded")
            db.execute(
                "INSERT INTO controlled_bank_instances_v1 VALUES (?)",
                (str(identifier),),
            )
