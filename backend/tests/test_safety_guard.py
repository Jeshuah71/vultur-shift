"""Synthetic safety policy and guard regressions; no real credentials or HTTP."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.compatibility_models import CapabilityResult, CompatibilityReport
from app.config import Settings
from app.safety_guard import EnvironmentSafetyGuard
from app.safety_models import (
    EnvironmentAuthorization,
    EnvironmentScope,
    SafetyDecision,
)
from app.safety_policy import (
    ClassifiedEnvironment,
    InstanceBinding,
    SafetyPolicy,
)
from app.target_registry import TargetRegistry
from app.targets import ObservationContract, ResetContract, TargetRegistration


class SafetyGuardTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
        self.registry = TargetRegistry()
        self.target = self.registry.register(TargetRegistration(
            name="Synthetic target", base_url="http://localhost:8003",
            reset=ResetContract(path="/reset"),
            observation=ObservationContract(path="/observe"),
        ))
        self.scope = EnvironmentScope(
            instance_id=uuid4(), instance_url="http://localhost:8000",
            project_id=101, environment_id=202,
        )
        self.revision = uuid4()
        self.grant = EnvironmentAuthorization(
            scope=self.scope, target_id=self.target.id,
            policy_revision=self.revision, issued_at=self.now,
            expires_at=self.now + timedelta(minutes=5),
        )
        self.policy = SafetyPolicy(
            revision=self.revision,
            instance=InstanceBinding(
                instance_id=self.scope.instance_id,
                instance_url=self.scope.instance_url,
            ),
            own_control_project_id=999,
            environments=(ClassifiedEnvironment(scope=self.scope, role="disposable"),),
            authorizations=(self.grant,),
        )
        self.settings = Settings()
        self.addCleanup(patch.stopall)
        patch("httpx.Client.send", side_effect=AssertionError("No real HTTP")).start()

    def report(self):
        capabilities = [CapabilityResult(
            capability=name, status="verified", reason="read_succeeded",
        ) for name in (
            "connection", "projects_read", "environments_read", "feature_states_read",
        )]
        capabilities.append(CapabilityResult(
            capability="target_registration", status="verified",
            reason="declaration_registered",
        ))
        capabilities.extend(CapabilityResult(
            capability=name, status="untested", reason="not_probed_read_only",
        ) for name in ("configuration_write", "target_observation", "target_reset"))
        return CompatibilityReport(
            project_id=101, environment_id=202, target_id=self.target.id,
            read_status="verified", capabilities=tuple(capabilities),
        )

    def guard(self, policy=None, clock=None):
        return EnvironmentSafetyGuard(
            policy or self.policy, self.registry,
            clock=clock or (lambda: self.now),
        )

    def assert_denial(self, reason, *, policy=None, scope=None, target=None,
                      settings=None, clock=None):
        with patch("app.safety_guard.check_compatibility") as probe:
            decision = self.guard(policy, clock).check(
                settings or self.settings, scope or self.scope,
                target or self.target.id,
            )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.model_dump(), {"reason": reason})
        probe.assert_not_called()

    def test_explicit_authorization_and_safe_decision(self):
        with patch("app.safety_guard.check_compatibility",
                   return_value=self.report()) as probe:
            decision = self.guard().check(self.settings, self.scope, self.target.id)
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.model_dump(), {"reason": "scope_authorized"})
        args, kwargs = probe.call_args
        self.assertIsNot(args[0], self.settings)
        self.assertIs(args[1], self.registry)
        self.assertEqual(args[2:], (101, 202))
        self.assertEqual(kwargs, {"target_id": self.target.id})

    def test_empty_policy_and_registration_do_not_authorize(self):
        empty = self.policy.model_copy(update={
            "environments": (), "authorizations": (),
        })
        self.assert_denial("scope_not_allowlisted", policy=empty)
        self.assert_denial("missing_authorization", policy=self.policy.model_copy(
            update={"authorizations": ()}
        ))

    def test_protected_and_unknown_roles_override_grants(self):
        for role, reason in (
            ("production", "protected_environment"),
            ("reference", "protected_environment"),
            ("unknown", "scope_not_allowlisted"),
        ):
            policy = self.policy.model_copy(update={"environments": (
                ClassifiedEnvironment(scope=self.scope, role=role),
            )})
            self.assert_denial(reason, policy=policy)

    def test_entire_own_control_project_is_protected(self):
        policy = self.policy.model_copy(update={"own_control_project_id": 101})
        self.assert_denial("protected_project", policy=policy)
        other_environment = self.scope.model_copy(update={"environment_id": 303})
        self.assert_denial("protected_project", policy=policy, scope=other_environment)

    def test_instance_identity_and_destination_must_match(self):
        for changes in (
            {"instance_id": uuid4()}, {"instance_url": "http://127.0.0.1:8000"},
        ):
            self.assert_denial("instance_mismatch", scope=self.scope.model_copy(
                update=changes
            ))
        self.assert_denial("instance_mismatch", settings=Settings(
            flagsmith_base_url="http://localhost:8001"
        ))

    def test_project_and_environment_ids_must_match(self):
        for changes in ({"project_id": 102}, {"environment_id": 203}):
            self.assert_denial("scope_not_allowlisted", scope=self.scope.model_copy(
                update=changes
            ))

    def test_unknown_and_wrong_registered_target(self):
        self.assert_denial("target_not_registered", target=uuid4())
        other = self.registry.register(TargetRegistration(
            name="Other target", base_url="http://127.0.0.1:8003",
            reset=ResetContract(path="/reset"),
            observation=ObservationContract(path="/observe"),
        ))
        self.assert_denial("target_mismatch", target=other.id)
        fresh_registry = TargetRegistry()
        decision = EnvironmentSafetyGuard(self.policy, fresh_registry).check(
            self.settings, self.scope, self.target.id
        )
        self.assertEqual(decision.reason, "target_not_registered")

    def test_revision_expiration_future_grants_and_bad_clocks(self):
        stale = self.policy.model_copy(update={"revision": uuid4()})
        self.assert_denial("stale_authorization", policy=stale)
        self.assert_denial("expired_authorization", clock=lambda: self.grant.expires_at)
        self.assert_denial("stale_authorization", clock=lambda: self.now - timedelta(1))
        self.assert_denial("invalid_request",
                           clock=lambda: self.now.replace(tzinfo=None))

        def broken_clock():
            raise RuntimeError("synthetic-private-clock-detail")

        self.assert_denial("invalid_request", clock=broken_clock)

    def test_expiration_during_probe_is_rechecked(self):
        times = iter((self.now, self.grant.expires_at))
        with patch("app.safety_guard.check_compatibility", return_value=self.report()):
            decision = self.guard(clock=lambda: next(times)).check(
                self.settings, self.scope, self.target.id
            )
        self.assertEqual(decision.reason, "expired_authorization")

    def test_invalid_compatibility_context_and_summaries(self):
        report = self.report()
        for changes in (
            {"project_id": 102}, {"environment_id": 203}, {"target_id": uuid4()},
            {"read_status": "partial"}, {"read_status": "failed"},
            {"read_status": "untested"}, {"capabilities": ()},
            {"capabilities": report.capabilities + report.capabilities[:1]},
        ):
            with self.subTest(changes=changes), patch(
                "app.safety_guard.check_compatibility",
                return_value=report.model_copy(update=changes),
            ):
                decision = self.guard().check(self.settings, self.scope, self.target.id)
                self.assertEqual(decision.reason, "invalid_compatibility")

    def test_each_required_capability_is_enforced(self):
        report = self.report()
        for index, original in enumerate(report.capabilities):
            modified = original.model_copy(update={
                "status": "failed", "reason": "permission_denied",
            })
            capabilities = list(report.capabilities)
            capabilities[index] = modified
            with patch("app.safety_guard.check_compatibility", return_value=(
                report.model_copy(update={"capabilities": tuple(capabilities)})
            )):
                decision = self.guard().check(self.settings, self.scope, self.target.id)
            self.assertEqual(decision.reason, "invalid_compatibility")

    def test_read_success_never_replaces_grant(self):
        no_grant = self.policy.model_copy(update={"authorizations": ()})
        self.assert_denial("missing_authorization", policy=no_grant)

    def test_upstream_exceptions_and_forged_reports_are_redacted(self):
        output = io.StringIO()
        for report in ({"raw": "synthetic-private-value"}, None):
            with patch("app.safety_guard.check_compatibility", return_value=report):
                decision = self.guard().check(self.settings, self.scope, self.target.id)
                self.assertEqual(decision.reason, "invalid_compatibility")
        with redirect_stdout(output), redirect_stderr(output), patch(
            "app.safety_guard.check_compatibility",
            side_effect=RuntimeError("synthetic-private-upstream-value"),
        ):
            decision = self.guard().check(self.settings, self.scope, self.target.id)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(decision.model_dump(), {"reason": "invalid_compatibility"})

    def test_invalid_requests_and_bypassed_model_validation(self):
        for scope in ({}, self.scope.model_copy(update={"project_id": True})):
            decision = self.guard().check(self.settings, scope, self.target.id)
            self.assertEqual(decision.reason, "invalid_request")
        self.assertEqual(self.guard().check(
            {}, self.scope, self.target.id
        ).reason, "invalid_request")
        self.assertEqual(self.guard().check(
            self.settings, self.scope, str(self.target.id)
        ).reason, "invalid_request")
        bad = self.policy.model_copy(update={"own_control_project_id": True})
        with self.assertRaisesRegex(ValueError, "^Invalid safety policy$"):
            self.guard(policy=bad)

    def test_real_f04_composition_with_synthetic_read_services(self):
        with (
            patch("app.compatibility.check_connection",
                  return_value=SimpleNamespace(connected=True)),
            patch("app.compatibility.list_projects",
                  return_value=[SimpleNamespace(id=101)]),
            patch("app.compatibility.list_environments", return_value=SimpleNamespace(
                results=[SimpleNamespace(id=202)]
            )),
            patch("app.compatibility.list_features", return_value=SimpleNamespace(
                results=[SimpleNamespace(state_available=True)]
            )),
        ):
            decision = self.guard().check(self.settings, self.scope, self.target.id)
        self.assertTrue(decision.allowed)

    def test_model_strictness_no_secret_fields_or_name_authorization(self):
        for changes in (
            {"project_id": True}, {"environment_id": 0},
            {"management_key": "synthetic-private-value"},
            {"environment_name": "Development"},
            {"instance_url": "https://example.com"},
        ):
            with self.assertRaises(ValidationError):
                EnvironmentScope.model_validate({**self.scope.model_dump(), **changes})
        with self.assertRaises(ValidationError):
            self.scope.project_id = 1
        with self.assertRaises(ValidationError):
            SafetyDecision(reason="synthetic-private-upstream-value")

    def test_grant_lifetime_must_be_positive_bounded_and_aware(self):
        for changes in (
            {"expires_at": self.now},
            {"expires_at": self.now + timedelta(minutes=16)},
            {"issued_at": self.now.replace(tzinfo=None)},
        ):
            with self.assertRaises(ValidationError):
                EnvironmentAuthorization.model_validate({
                    **self.grant.model_dump(), **changes,
                })

    def test_dst_fold_cannot_extend_authorization_lifetime(self):
        zone = ZoneInfo("America/Denver")
        issued = datetime(2026, 11, 1, 1, 0, tzinfo=zone, fold=0)
        expires = datetime(2026, 11, 1, 1, 10, tzinfo=zone, fold=1)
        with self.assertRaises(ValidationError):
            EnvironmentAuthorization.model_validate({
                **self.grant.model_dump(),
                "issued_at": issued, "expires_at": expires,
            })

    def test_dst_fold_clock_cannot_authorize_before_actual_issue_time(self):
        zone = ZoneInfo("America/Denver")
        issued = datetime(2026, 11, 1, 1, 0, tzinfo=zone, fold=1)
        expires = datetime(2026, 11, 1, 1, 10, tzinfo=zone, fold=1)
        now = datetime(2026, 11, 1, 1, 5, tzinfo=zone, fold=0)
        grant = EnvironmentAuthorization.model_validate({
            **self.grant.model_dump(), "issued_at": issued, "expires_at": expires,
        })
        policy = self.policy.model_copy(update={"authorizations": (grant,)})
        with patch("app.safety_guard.check_compatibility",
                   return_value=self.report()) as probe:
            decision = self.guard(policy, clock=lambda: now).check(
                self.settings, self.scope, self.target.id
            )
        self.assertEqual(decision.reason, "stale_authorization")
        probe.assert_not_called()

    def test_policy_duplicates_cross_instance_and_mutable_inputs_rejected(self):
        for changes in (
            {"environments": self.policy.environments * 2},
            {"authorizations": (self.grant, self.grant)},
            {"environments": list(self.policy.environments)},
            {"instance": InstanceBinding(
                instance_id=uuid4(), instance_url=self.scope.instance_url,
            )},
        ):
            with self.assertRaises(ValidationError):
                SafetyPolicy.model_validate({**self.policy.model_dump(), **changes})

    def test_policy_resource_limits(self):
        for field, count in (("environments", 129), ("authorizations", 33)):
            value = (
                self.policy.environments[0] if field == "environments" else self.grant
            )
            with self.assertRaises(ValidationError):
                SafetyPolicy.model_validate({
                    **self.policy.model_dump(), field: (value,) * count,
                })

    def test_constructor_rejects_invalid_dependencies(self):
        for policy, registry, clock in (
            ({}, self.registry, lambda: self.now),
            (self.policy, {}, lambda: self.now),
            (self.policy, self.registry, None),
        ):
            with self.assertRaises(ValueError):
                EnvironmentSafetyGuard(policy, registry, clock=clock)
