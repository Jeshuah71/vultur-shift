"""Explicit controlled read evidence; no Flagsmith client or credentials."""

from app.compatibility_models import CapabilityResult, CompatibilityReport
from app.controlled_bank_adapter import ControlledBankAdapter


class ControlledReadProbe:
    """Server-injected evidence source bound to the actual owned Bank store.

    Existing F29 classification/grant/expiry checks still run. These familiar
    report fields describe synthetic scope reads, never live API verification.
    The guard and experiment records explicitly retain controlled mode.
    """

    def __init__(self, adapter: ControlledBankAdapter):
        self.adapter = adapter

    def __call__(self, settings, registry, project_id, environment_id, *, target_id):
        scope = self.adapter._scope
        if (
            registry is not self.adapter._registry
            or project_id != scope.project_id
            or environment_id != scope.environment_id
            or settings.flagsmith_base_url.removesuffix("/") != scope.instance_url
        ):
            raise ValueError("Controlled evidence binding mismatch")
        self.adapter.read(scope, target_id, tuple(sorted(self.adapter._flags)))
        capabilities = tuple(
            CapabilityResult(
                capability=name, status="verified", reason="read_succeeded"
            )
            for name in (
                "connection",
                "projects_read",
                "environments_read",
                "feature_states_read",
            )
        )
        return CompatibilityReport(
            project_id=project_id,
            environment_id=environment_id,
            target_id=target_id,
            read_status="verified",
            capabilities=capabilities
            + (
                CapabilityResult(
                    capability="target_registration",
                    status="verified",
                    reason="declaration_registered",
                ),
            )
            + tuple(
                CapabilityResult(
                    capability=name, status="untested", reason="not_probed_read_only"
                )
                for name in (
                    "configuration_write",
                    "target_observation",
                    "target_reset",
                )
            ),
        )
