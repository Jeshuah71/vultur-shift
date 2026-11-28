"""Controlled Bank configuration adapter; no live Flagsmith integration."""

from datetime import datetime, timezone
from types import MappingProxyType
from typing import TYPE_CHECKING, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.restoration_contracts import (
    RestorationAdapterError,
    RestorationChange,
    RestorationObservation,
)
from app.runner_contracts import RunnerChange
from app.safety_models import EnvironmentScope
from app.scenario_bank_fixtures import BANK_FLAG_NAMES
from app.scenario_baseline import ScenarioTarget
from app.scenario_configuration import ScenarioModel
from app.snapshot_models import FeatureSnapshot, SnapshotValue
from app.state_generator import MAX_FLAG_ID
from app.target_registry import TargetRegistry

if TYPE_CHECKING:
    from bank_sandbox.store import BankStore


class ControlledBankFlag(ScenarioModel):
    """Explicit synthetic mapping supplied by trusted server/test setup."""

    name: str
    feature_id: int = Field(gt=0, le=MAX_FLAG_ID)
    feature_state_id: int = Field(gt=0, le=MAX_FLAG_ID)

    @model_validator(mode="after")
    def require_bank_flag(self) -> Self:
        if self.name not in BANK_FLAG_NAMES:
            raise ValueError("Unknown controlled Bank flag")
        return self


class ControlledBankAdapter:
    """Bind one Bank store to one current target and exact environment scope."""

    def __init__(
        self,
        *,
        store: "BankStore",
        registry: TargetRegistry,
        target: ScenarioTarget,
        scope: EnvironmentScope,
        flags: tuple[ControlledBankFlag, ...],
    ) -> None:
        try:
            # Import only when constructing this optional controlled adapter.
            # Ordinary backend imports do not require the sandbox package.
            from bank_sandbox.store import BankStore

            if type(store) is not BankStore:
                raise ValueError("A controlled Bank store is required")
            if type(registry) is not TargetRegistry:
                raise ValueError("A current registry is required")

            binding = ScenarioTarget.model_validate(target)
            selected_scope = EnvironmentScope.model_validate(
                scope.model_dump()
            )
            if selected_scope.instance_id.int == 0:
                raise ValueError("Instance identifier must not be nil")

            if type(flags) is not tuple or len(flags) != len(BANK_FLAG_NAMES):
                raise ValueError("Exactly six mappings are required")

            mappings = tuple(
                ControlledBankFlag.model_validate(item) for item in flags
            )
            if {item.name for item in mappings} != set(BANK_FLAG_NAMES):
                raise ValueError("Bank flag mappings are incomplete")
            if len({item.feature_id for item in mappings}) != len(mappings):
                raise ValueError("Feature identifiers must be unique")
            if len({item.feature_state_id for item in mappings}) != len(mappings):
                raise ValueError("Feature-state identifiers must be unique")

            if (
                binding.registration.reset.path != "/reset"
                or binding.registration.observation.path != "/observe"
                or registry.get(binding.target_id).registration
                != binding.registration
            ):
                raise ValueError("Target contracts do not match")

        except Exception:
            raise RestorationAdapterError("adapter_unavailable") from None

        self._store = store
        self._registry = registry
        self._target = binding
        self._scope = selected_scope

        # Copy into a read-only mapping. Changing the caller's collection
        # cannot silently redirect an existing adapter to another flag.
        self._flags = MappingProxyType({
            item.feature_id: item for item in mappings
        })

    def _require_binding(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
    ) -> None:
        try:
            selected = EnvironmentScope.model_validate(scope.model_dump())
            if (
                type(target_id) is not UUID
                or target_id != self._target.target_id
                or selected != self._scope
                or self._registry.get(target_id).registration
                != self._target.registration
            ):
                raise ValueError("Binding mismatch")
        except Exception:
            raise RestorationAdapterError("adapter_unavailable") from None

        # Binding is not authorization. The runner/F31 must still invoke
        # F29 at the write boundary and enforce snapshots/journal/locking.
        # Unknown registry identities after restart fail closed.

    def _require_mapping(
        self,
        feature_id: int,
        feature_state_id: int,
    ) -> ControlledBankFlag:
        mapping = self._flags.get(feature_id)
        if mapping is None or mapping.feature_state_id != feature_state_id:
            raise RestorationAdapterError("configuration_conflict")
        return mapping

    def read(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        feature_ids: tuple[int, ...],
    ) -> RestorationObservation:
        """Read current committed storage, never a cached write response."""

        self._require_binding(scope, target_id)

        try:
            if (
                type(feature_ids) is not tuple
                or not 1 <= len(feature_ids) <= len(self._flags)
                or any(type(identifier) is not int for identifier in feature_ids)
                or len(set(feature_ids)) != len(feature_ids)
                or any(identifier not in self._flags for identifier in feature_ids)
            ):
                raise ValueError("Invalid selected features")

            # observe() opens a fresh SQLite read transaction.
            # Only flag values enter the configuration result; account and
            # transaction data remain outside this adapter's output.
            observed = self._store.observe()
            values = observed["flags"]
            if (
                type(values) is not dict
                or set(values) != set(BANK_FLAG_NAMES)
                or any(type(value) is not bool for value in values.values())
            ):
                raise ValueError("Invalid observed flags")

            features = tuple(
                FeatureSnapshot(
                    feature_id=identifier,
                    feature_state_id=self._flags[identifier].feature_state_id,
                    enabled=values[self._flags[identifier].name],
                    # Synthetic Bank flags have no remote configuration.
                    # Null describes this controlled model, not Flagsmith.
                    remote_value=SnapshotValue(kind="null", value=None),
                )
                for identifier in sorted(feature_ids)
            )
            return RestorationObservation(
                scope=self._scope,
                target_id=self._target.target_id,
                observed_at=datetime.now(timezone.utc),
                features=features,
            )
        except Exception:
            raise RestorationAdapterError("adapter_unavailable") from None

    def _write(
        self,
        mapping: ControlledBankFlag,
        *,
        expected: bool,
        desired: bool,
    ) -> None:
        from bank_sandbox.models import FlagChange
        from bank_sandbox.store import BankError

        try:
            # The storage method compares and writes inside ONE transaction,
            # including the persistent engine-writer initialization.
            # Discard its response: callers must independently read afterward.
            self._store.compare_and_set_flag(
                FlagChange(name=mapping.name, enabled=desired),
                expected_enabled=expected,
            )
        except BankError as error:
            code = (
                "configuration_conflict"
                if error.code == "configuration_conflict"
                else "outcome_unknown"
            )
            raise RestorationAdapterError(code) from None
        except Exception:
            # A failure around commit can leave an uncertain outcome.
            # Do not claim no effect, expose raw errors or retry blindly.
            raise RestorationAdapterError("outcome_unknown") from None

    def apply_change(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        change: RunnerChange,
    ) -> None:
        self._require_binding(scope, target_id)
        try:
            validated = RunnerChange.model_validate(change)
        except Exception:
            raise RestorationAdapterError("adapter_unavailable") from None

        mapping = self._require_mapping(
            validated.change.flag_id,
            validated.feature_state_id,
        )
        self._write(
            mapping,
            expected=validated.change.previous_value,
            desired=validated.change.new_value,
        )

    def compare_and_set(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        change: RestorationChange,
    ) -> None:
        """Implement F31's unchanged atomic conditional-write contract."""

        self._require_binding(scope, target_id)
        try:
            # Reconstruct legacy nested models to revalidate typed values.
            validated = RestorationChange.model_validate(
                change.model_dump()
            )
        except Exception:
            raise RestorationAdapterError("adapter_unavailable") from None

        if validated.field_name != "enabled":
            raise RestorationAdapterError("conditional_write_unsupported")

        mapping = self._require_mapping(
            validated.feature_id,
            validated.feature_state_id,
        )
        self._write(
            mapping,
            expected=validated.expected_current.value,
            desired=validated.desired_original.value,
        )


# Adapter pattern: translate existing runner/restoration contracts into
# Bank storage operations without duplicating transaction algorithms.
#
# The store and ID mapping are trusted setup dependencies, never HTTP input.
# Their binding does not authenticate database replacement or persist target
# identity across restarts. Live execution remains blocked on those concerns.
#
# Configuration readback is separate from application-effective observation.
# The future runner must also capture the target's F14 observation evidence.
# This adapter performs no reset, authorization, journaling or automatic retry.
