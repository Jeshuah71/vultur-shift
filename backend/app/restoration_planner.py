"""Pure desired-state restoration planning; never perform external writes."""

from app.recovery_events import JournalEvent
from app.recovery_models import RecoveryExperiment
from app.recovery_state import replay_recovery, value_digest
from app.restoration_contracts import RestorationChange, RestorationObservation
from app.snapshot_models import ConfigurationSnapshot, FeatureSnapshot, SnapshotValue


class RestorationPlanError(Exception):
    """Fixed planning errors without configuration values."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _field_value(feature: FeatureSnapshot, field_name: str) -> SnapshotValue:
    if field_name == "enabled":
        return SnapshotValue(kind="boolean", value=feature.enabled)
    return feature.remote_value


def plan_restoration(
    snapshot: ConfigurationSnapshot,
    experiment: RecoveryExperiment,
    events: tuple[JournalEvent, ...],
    observation: RestorationObservation,
) -> tuple[RestorationChange, ...]:
    """Return deterministic safe differences, or reject a conflicting state."""

    if (
        type(snapshot) is not ConfigurationSnapshot
        or type(observation) is not RestorationObservation
    ):
        raise RestorationPlanError("invalid_restoration_input")

    try:
        original = ConfigurationSnapshot.model_validate(
            snapshot.model_dump(warnings="error")
        )
        observed = RestorationObservation.model_validate(
            observation.model_dump(warnings="error")
        )

        # Revalidate journal history and its exact snapshot binding.
        view = replay_recovery(experiment, original, events)
    except Exception:
        raise RestorationPlanError("invalid_restoration_input") from None

    if view.lifecycle in {"cancelled", "manual_required"}:
        raise RestorationPlanError("restoration_not_permitted")

    if observed.scope != original.scope or observed.target_id != original.target_id:
        raise RestorationPlanError("restoration_context_mismatch")
    if observed.observed_at < experiment.created_at:
        raise RestorationPlanError("stale_restoration_observation")

    originals = {feature.feature_id: feature for feature in original.features}
    current = {feature.feature_id: feature for feature in observed.features}
    if set(originals) != set(current):
        raise RestorationPlanError("incomplete_restoration_observation")

    expected = {}
    for feature in original.features:
        for field_name in ("enabled", "remote_value"):
            expected[(feature.feature_id, field_name)] = value_digest(
                _field_value(feature, field_name)
            )

    baseline = dict(expected)
    touched = set()

    for progress in view.operations:
        intent = progress.intent
        key = (intent.feature_id, intent.field_name)
        touched.add(key)
        if progress.status == "confirmed":
            expected[key] = intent.intended_after_digest

    allowed = {
        key: {baseline[key], expected[key]}
        for key in touched
    }
    for progress in view.operations:
        if progress.status != "confirmed":
            intent = progress.intent
            allowed[(intent.feature_id, intent.field_name)].update({
                intent.expected_before_digest,
                intent.intended_after_digest,
            })

    restorations = {
        (progress.intent.feature_id, progress.intent.field_name): progress
        for progress in view.restorations
    }
    changes: list[RestorationChange] = []

    for feature_id in sorted(originals):
        before = originals[feature_id]
        now = current[feature_id]

        if now.feature_state_id != before.feature_state_id:
            raise RestorationPlanError("restoration_feature_state_mismatch")

        for field_name in ("enabled", "remote_value"):
            key = (feature_id, field_name)
            current_value = _field_value(now, field_name)
            desired_value = _field_value(before, field_name)
            digest = value_digest(current_value)

            # Desired-state reconciliation is idempotent: an original value
            # needs no write, regardless of how many times recovery runs.
            if digest == baseline[key]:
                continue

            if view.lifecycle == "restored":
                raise RestorationPlanError("restored_configuration_changed")

            # An untouched field changed outside this experiment. Do not
            # overwrite somebody else's work while trying to compensate.
            if key not in touched or digest not in allowed[key]:
                raise RestorationPlanError("restoration_configuration_conflict")

            prior_restore = restorations.get(key)
            if prior_restore is not None:
                if (
                    prior_restore.status == "confirmed"
                    or digest != prior_restore.intent.expected_before_digest
                ):
                    raise RestorationPlanError("restoration_configuration_conflict")

            changes.append(RestorationChange(
                feature_id=feature_id,
                feature_state_id=before.feature_state_id,
                field_name=field_name,
                expected_current=current_value,
                desired_original=desired_value,
            ))

    return tuple(changes)

