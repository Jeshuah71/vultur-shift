"""Durable target enrollment and independent restart identity checks.

This is opt-in infrastructure, not automatic rebinding or write authorization.
A URL is a location, not a durable identity: a replacement process can reuse it.
"""

from datetime import datetime, timezone
from typing import Callable, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, field_validator, model_validator

from app.experiment_models import Digest, evidence_fingerprint
from app.safety_models import EnvironmentScope
from app.scenario_configuration import ScenarioModel
from app.target_registry import RegisteredTarget


class _ScopedIdentity(ScenarioModel):
    scope: EnvironmentScope

    @field_validator("scope")
    @classmethod
    def revalidate_scope(cls, scope):
        return EnvironmentScope.model_validate(scope.model_dump(warnings="error"))


class TargetEnrollment(_ScopedIdentity):
    target_id: UUID
    incarnation_id: UUID
    target: RegisteredTarget
    fixture_fingerprint: Digest

    @field_validator("target")
    @classmethod
    def revalidate_target(cls, target):
        from app.targets import TargetRegistration

        target = RegisteredTarget.model_validate(target.model_dump(warnings="error"))
        TargetRegistration.model_validate(
            target.registration.model_dump(warnings="error")
        )
        return target

    @model_validator(mode="after")
    def identities(self):
        if (
            self.target_id != self.target.id
            or self.target_id.int == 0
            or self.incarnation_id.int == 0
        ):
            raise ValueError("Invalid enrollment identity")
        return self

    @property
    def registration_fingerprint(self):
        return evidence_fingerprint(self.target.registration.model_dump(mode="json"))


class IdentityChallenge(ScenarioModel):
    nonce: UUID
    target_id: UUID


class IdentityWitness(_ScopedIdentity):
    nonce: UUID
    target_id: UUID
    incarnation_id: UUID
    registration_fingerprint: Digest
    fixture_fingerprint: Digest
    observed_at: AwareDatetime


class VerifiedIdentity(ScenarioModel):
    target_id: UUID
    incarnation_id: UUID
    registration_fingerprint: Digest
    fixture_fingerprint: Digest
    write_authorized: Literal[False] = False
    binding_installed: Literal[False] = False


class TargetIdentityCatalog:
    """Private immutable metadata; observations must come from trusted probes.

    Matching metadata does not authenticate a malicious target. Deployment must
    supply an independently trusted incarnation witness (not an echoed nonce).
    F29/F31 still enforce their own target, scope and current authorization.
    No HTTP endpoint accepts enrollment or a caller-supplied successful witness.
    """

    def __init__(self, store):
        self.store = store

    def enroll(self, enrollment: TargetEnrollment):
        enrollment = TargetEnrollment.model_validate(enrollment)
        return self.store.save_artifact(
            enrollment.target_id, "target_identity", enrollment
        )

    def get(self, target_id: UUID):
        return self.store.get_artifact(target_id, "target_identity", TargetEnrollment)

    def verify(
        self, target_id: UUID, probe: Callable[[IdentityChallenge], IdentityWitness]
    ) -> VerifiedIdentity:
        enrollment = self.get(target_id)
        started = datetime.now(timezone.utc)
        challenge = IdentityChallenge(nonce=uuid4(), target_id=target_id)
        # The service creates the challenge and invokes the independent probe;
        # clients cannot authorize themselves by submitting matching metadata.
        try:
            witness = IdentityWitness.model_validate(probe(challenge))
        except Exception:
            raise ValueError("target_identity_unavailable") from None
        completed = datetime.now(timezone.utc)
        if (
            witness.nonce != challenge.nonce
            or witness.target_id != target_id
            or witness.incarnation_id != enrollment.incarnation_id
            or witness.scope != enrollment.scope
            or witness.registration_fingerprint != enrollment.registration_fingerprint
            or witness.fixture_fingerprint != enrollment.fixture_fingerprint
            or not started <= witness.observed_at <= completed
        ):
            raise ValueError("target_identity_mismatch")
        return VerifiedIdentity(
            target_id=target_id,
            incarnation_id=enrollment.incarnation_id,
            registration_fingerprint=enrollment.registration_fingerprint,
            fixture_fingerprint=enrollment.fixture_fingerprint,
        )
