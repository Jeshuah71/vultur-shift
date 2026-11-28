"""Fail-closed environment checks; never execute configuration mutations."""

from collections.abc import Callable
from datetime import datetime, timezone
from uuid import UUID

from app.compatibility import check_compatibility
from app.compatibility_models import CompatibilityReport
from app.config import Settings
from app.safety_models import EnvironmentScope, SafetyDecision
from app.safety_policy import SafetyPolicy
from app.target_registry import TargetRegistry, TargetRegistryError


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EnvironmentSafetyGuard:
    """Evaluate trusted policy separately from registration and execution."""

    def __init__(
        self,
        policy: SafetyPolicy,
        registry: TargetRegistry,
        *,
        clock: Callable[[], datetime] = _utc_now,
        compatibility_probe: Callable | None = None,
        evidence_mode: str = "live",
    ) -> None:
        # Dependencies are server-owned. Never build this guard from an
        # experiment request, or let that request choose its clock or policy.
        if type(policy) is not SafetyPolicy:
            raise ValueError("A SafetyPolicy is required")
        if type(registry) is not TargetRegistry:
            raise ValueError("A TargetRegistry is required")
        if not callable(clock):
            raise ValueError("A server clock is required")
        if (
            evidence_mode not in {"live", "controlled"}
            or (evidence_mode == "live" and compatibility_probe is not None)
            or (evidence_mode == "controlled" and not callable(compatibility_probe))
        ):
            raise ValueError("Invalid trusted compatibility evidence source")

        try:
            # Revalidate a detached snapshot, including nested models.
            # Pydantic model_copy/model_construct can bypass validation.
            self._policy = SafetyPolicy.model_validate(
                policy.model_dump(warnings="error")
            )
        except Exception:
            raise ValueError("Invalid safety policy") from None

        self._registry = registry
        self._clock = clock
        self._compatibility_probe = compatibility_probe
        self._evidence_mode = evidence_mode

    def check(
        self,
        settings: Settings,
        scope: EnvironmentScope,
        target_id: UUID,
    ) -> SafetyDecision:
        """Authorize only this scope now; do not issue an execution token."""

        if (
            type(settings) is not Settings
            or type(scope) is not EnvironmentScope
            or type(target_id) is not UUID
        ):
            return SafetyDecision(reason="invalid_request")

        try:
            selected = EnvironmentScope.model_validate(
                scope.model_dump(warnings="error")
            )

            # Snapshot settings without loading environment variables.
            # Credentials stay backend-only and are never returned or logged.
            configured = Settings(
                flagsmith_base_url=settings.flagsmith_base_url,
                flagsmith_management_key=settings.flagsmith_management_key,
                http_timeout_seconds=settings.http_timeout_seconds,
            )
        except Exception:
            return SafetyDecision(reason="invalid_request")

        instance = self._policy.instance
        if (
            selected.instance_id != instance.instance_id
            or selected.instance_url != instance.instance_url
            or configured.flagsmith_base_url.removesuffix("/") != instance.instance_url
        ):
            return SafetyDecision(reason="instance_mismatch")

        # Deny protected resources before considering any positive grant.
        if selected.project_id == self._policy.own_control_project_id:
            return SafetyDecision(reason="protected_project")

        classification = next(
            (
                environment
                for environment in self._policy.environments
                if environment.scope == selected
            ),
            None,
        )
        if classification is None or classification.role == "unknown":
            return SafetyDecision(reason="scope_not_allowlisted")

        if classification.role in {"production", "reference"}:
            return SafetyDecision(reason="protected_environment")

        # Defense in depth: only an explicit disposable classification passes.
        if classification.role != "disposable":
            return SafetyDecision(reason="scope_not_allowlisted")

        try:
            self._registry.get(target_id)
        except TargetRegistryError:
            return SafetyDecision(reason="target_not_registered")

        scoped_grants = tuple(
            grant for grant in self._policy.authorizations if grant.scope == selected
        )
        if not scoped_grants:
            return SafetyDecision(reason="missing_authorization")

        grant = next(
            (item for item in scoped_grants if item.target_id == target_id),
            None,
        )
        if grant is None:
            return SafetyDecision(reason="target_mismatch")

        if grant.policy_revision != self._policy.revision:
            return SafetyDecision(reason="stale_authorization")

        time_decision = self._check_time(grant.issued_at, grant.expires_at)
        if time_decision is not None:
            return time_decision

        try:
            # Authentication/read access is evidence, not authorization.
            # Only the separate policy checks above can permit this scope.
            # Controlled evidence is explicitly selected by trusted setup;
            # policy, scope, protected-resource and expiry checks are unchanged.
            probe = self._compatibility_probe or check_compatibility
            report = probe(
                configured,
                self._registry,
                selected.project_id,
                selected.environment_id,
                target_id=target_id,
            )
            compatible = self._valid_report(report, selected, target_id)
        except Exception:
            # At this boundary, unexpected integration errors also deny.
            # Never expose exception text or a sensitive upstream response.
            return SafetyDecision(reason="invalid_compatibility")

        if not compatible:
            return SafetyDecision(reason="invalid_compatibility")

        # Read probes take time. A grant that expired during them must fail.
        time_decision = self._check_time(grant.issued_at, grant.expires_at)
        if time_decision is not None:
            return time_decision

        # This decision is not reusable permission for a later write.
        # Future mutation code must recheck at its execution boundary and
        # require snapshots, journaling and locking independently.
        return SafetyDecision(reason="scope_authorized")

    def _check_time(
        self,
        issued_at: datetime,
        expires_at: datetime,
    ) -> SafetyDecision | None:
        try:
            now = self._clock()
            if type(now) is not datetime or now.utcoffset() is None:
                return SafetyDecision(reason="invalid_request")

            # Compare actual instants, not ambiguous local clock readings.
            now = now.astimezone(timezone.utc)
            issued = issued_at.astimezone(timezone.utc)
            expires = expires_at.astimezone(timezone.utc)

            if now < issued:
                return SafetyDecision(reason="stale_authorization")
            if now >= expires:
                return SafetyDecision(reason="expired_authorization")
        except Exception:
            return SafetyDecision(reason="invalid_request")
        return None

    @staticmethod
    def _valid_report(
        report: CompatibilityReport,
        scope: EnvironmentScope,
        target_id: UUID,
    ) -> bool:
        if type(report) is not CompatibilityReport:
            return False

        validated = CompatibilityReport.model_validate(
            report.model_dump(warnings="error")
        )
        if (
            validated.project_id != scope.project_id
            or validated.environment_id != scope.environment_id
            or validated.target_id != target_id
            or validated.read_status != "verified"
        ):
            return False

        expected = {
            "connection": ("verified", "read_succeeded"),
            "projects_read": ("verified", "read_succeeded"),
            "environments_read": ("verified", "read_succeeded"),
            "feature_states_read": ("verified", "read_succeeded"),
            "target_registration": ("verified", "declaration_registered"),
            "configuration_write": ("untested", "not_probed_read_only"),
            "target_observation": ("untested", "not_probed_read_only"),
            "target_reset": ("untested", "not_probed_read_only"),
        }
        observed = {
            item.capability: (item.status, item.reason)
            for item in validated.capabilities
        }

        # Comparing length also rejects duplicate capability entries.
        return len(validated.capabilities) == len(expected) and observed == expected
