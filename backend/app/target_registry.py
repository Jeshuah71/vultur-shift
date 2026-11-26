"""Process-local target registration; no network or Flagsmith operations."""

from threading import Lock
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict

from app.targets import TargetRegistration


class TargetRegistryError(Exception):
    """Safe registry error for later translation into an HTTP response."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class RegisteredTarget(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    id: UUID
    registration: TargetRegistration


class TargetRegistry:
    """Store one declaration per approved origin until the process restarts."""

    def __init__(self) -> None:
        self._targets: dict[str, RegisteredTarget] = {}
        self._lock = Lock()

    def register(self, registration: TargetRegistration) -> RegisteredTarget:
        # Revalidate a plain snapshot rather than trusting a model that
        # another caller could have created through validation-bypass methods.
        validated = TargetRegistration.model_validate(
            registration.model_dump()
        )

        # FastAPI can run synchronous routes concurrently. Checking and
        # inserting must happen under the same lock to prevent races.
        with self._lock:
            existing = self._targets.get(validated.base_url)

            if existing is not None:
                if existing.registration == validated:
                    return existing
                raise TargetRegistryError("target_conflict")

            target = RegisteredTarget(
                id=uuid4(),
                registration=validated,
            )
            self._targets[validated.base_url] = target
            return target

    def list_targets(self) -> list[RegisteredTarget]:
        with self._lock:
            # Return a new list so callers cannot modify the registry container.
            return list(self._targets.values())

    def get(self, target_id: UUID) -> RegisteredTarget:
        with self._lock:
            for target in self._targets.values():
                if target.id == target_id:
                    return target

        raise TargetRegistryError("target_not_found")