"""Target contract tests require no running target or Flagsmith service."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from pydantic import ValidationError

from app.target_registry import TargetRegistry, TargetRegistryError
from app.targets import TargetRegistration


class TargetContractTests(unittest.TestCase):
    def payload(self) -> dict:
        return {
            "name": "Vultur Bank Sandbox",
            "base_url": "http://127.0.0.1:8003/",
            "reset": {"path": "/reset"},
            "observation": {"path": "/observe"},
        }

    def test_valid_registration_normalizes_without_http(self) -> None:
        with patch("httpx.Client") as client:
            target = TargetRegistration.model_validate(self.payload())
            client.assert_not_called()
        self.assertEqual(target.base_url, "http://127.0.0.1:8003")
        self.assertEqual(target.reset.method, "POST")
        self.assertEqual(target.observation.method, "GET")
        self.assertEqual(
            TargetRegistration.model_validate({
                **self.payload(), "base_url": "http://localhost:8003",
            }).base_url, "http://localhost:8003",
        )

    def test_unapproved_origins_rejected(self) -> None:
        for url in (
            "http://localhost:8000", "http://127.0.0.1:8002",
            "http://example.com:8003", "http://localhost.example:8003",
            "http://user:synthetic@localhost:8003", "http://localhost:8003?",
            "http://localhost:8003#", "http://localhost:8003//",
            "http://localhost:8003/reset", "http://localhost:8003\n",
            "http://127.1:8003", "http://2130706433:8003",
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError):
                TargetRegistration.model_validate({**self.payload(), "base_url": url})

    def test_paths_cannot_override_or_escape_origin(self) -> None:
        for field in ("reset", "observation"):
            for path in (
                "https://example.com", "//example.com/reset", "/../reset",
                "/%2e%2e/reset", "/reset?execute=true", "/reset#fragment",
                "/reset\\observe", "/reset\n", "/", "/reset//observe",
            ):
                with self.subTest(field=field, path=path), self.assertRaises(
                    ValidationError
                ):
                    TargetRegistration.model_validate({
                        **self.payload(), field: {"path": path},
                    })

    def test_methods_and_unknown_authorization_fields_rejected(self) -> None:
        for override in (
            {"reset": {"path": "/reset", "method": "GET"}},
            {"observation": {"path": "/observe", "method": "POST"}},
            {"flagsmith_mutations_authorized": True},
            {"management_key": "synthetic-private-key"},
            {"reset": {"path": "/reset", "authorized": True}},
        ):
            with self.subTest(override=override), self.assertRaises(ValidationError):
                TargetRegistration.model_validate({**self.payload(), **override})

    def test_blank_names_rejected_and_names_trimmed(self) -> None:
        with self.assertRaises(ValidationError):
            TargetRegistration.model_validate({**self.payload(), "name": "   "})
        target = TargetRegistration.model_validate({
            **self.payload(), "name": "  Vultur Bank  ",
        })
        self.assertEqual(target.name, "Vultur Bank")

    def test_registration_and_nested_contracts_are_frozen(self) -> None:
        target = TargetRegistration.model_validate(self.payload())
        with self.assertRaises(ValidationError):
            target.base_url = "http://example.com"
        with self.assertRaises(ValidationError):
            target.reset.path = "/changed"


class TargetRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = TargetRegistry()
        self.declaration = TargetRegistration.model_validate({
            "name": "Vultur Bank Sandbox", "base_url": "http://127.0.0.1:8003",
            "reset": {"path": "/reset"}, "observation": {"path": "/observe"},
        })

    def test_register_get_and_duplicate_without_http(self) -> None:
        with patch("httpx.Client") as client:
            first = self.registry.register(self.declaration)
            duplicate = self.registry.register(self.declaration)
            client.assert_not_called()
        self.assertEqual(first.id, duplicate.id)
        self.assertEqual(self.registry.get(first.id), first)
        self.assertEqual(len(self.registry.list_targets()), 1)

    def test_conflict_preserves_original_registration(self) -> None:
        original = self.registry.register(self.declaration)
        changed = TargetRegistration.model_validate({
            **self.declaration.model_dump(), "name": "Changed",
        })
        with self.assertRaises(TargetRegistryError) as caught:
            self.registry.register(changed)
        self.assertEqual(caught.exception.code, "target_conflict")
        self.assertEqual(self.registry.get(original.id), original)

    def test_unknown_id(self) -> None:
        with self.assertRaises(TargetRegistryError) as caught:
            self.registry.get(uuid4())
        self.assertEqual(caught.exception.code, "target_not_found")

    def test_snapshot_and_registry_instances_are_independent(self) -> None:
        self.registry.register(self.declaration)
        snapshot = self.registry.list_targets()
        snapshot.clear()
        self.assertEqual(len(self.registry.list_targets()), 1)
        self.assertEqual(TargetRegistry().list_targets(), [])

    def test_validation_bypass_models_rejected_before_storage(self) -> None:
        for changes in (
            {"base_url": "http://example.com"},
            {"reset": self.declaration.reset.model_copy(update={
                "path": "//example.com/reset",
            })},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.registry.register(self.declaration.model_copy(update=changes))
        self.assertEqual(self.registry.list_targets(), [])

    def test_concurrent_duplicates_share_one_identifier(self) -> None:
        # Two short-lived threads exercise the compound check-and-insert lock.
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                lambda _: self.registry.register(self.declaration), range(4)
            ))
        self.assertEqual(len({result.id for result in results}), 1)
        self.assertEqual(len(self.registry.list_targets()), 1)
