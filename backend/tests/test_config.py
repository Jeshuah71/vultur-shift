"""Configuration tests use explicit synthetic mappings, never os.environ."""

import unittest

from pydantic import ValidationError

from app.config import Settings, load_settings


class SettingsTests(unittest.TestCase):
    def test_defaults(self) -> None:
        settings = load_settings({})
        self.assertEqual(settings.flagsmith_base_url, "http://localhost:8000")
        self.assertEqual(settings.http_timeout_seconds, 5.0)
        self.assertIsNone(settings.flagsmith_management_key)

    def test_allowed_urls(self) -> None:
        for url in (
            "http://localhost:8000", "http://127.0.0.1:8000/",
            "http://[::1]:8000", "https://localhost", "http://localhost:65535",
        ):
            with self.subTest(url=url):
                self.assertEqual(
                    Settings(flagsmith_base_url=url).flagsmith_base_url, url
                )

    def test_rejected_urls(self) -> None:
        for url in (
            "http://example.com", "http://localhost.example", "ftp://localhost",
            "http://user:synthetic@localhost", "http://@localhost",
            "http://localhost/api/v1/", "http://localhost?", "http://localhost#",
            "http://localhost:", "http://localhost:0", "http://localhost:65536",
            "http://localhost:abc", "http://[::1", "http://local\nhost",
            " http://localhost", "http://localhost/\x00",
        ):
            with self.subTest(url=url), self.assertRaises(ValidationError):
                Settings(flagsmith_base_url=url)

    def test_timeout_bounds(self) -> None:
        for timeout in (0.1, 30):
            with self.subTest(timeout=timeout):
                self.assertEqual(
                    Settings(http_timeout_seconds=timeout).http_timeout_seconds, timeout
                )
        for timeout in (0, -1, 31, float("inf"), float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValidationError):
                Settings(http_timeout_seconds=timeout)

    def test_mapping_and_secret_exclusion(self) -> None:
        settings = load_settings({
            "FLAGSMITH_BASE_URL": "http://127.0.0.1:8000/",
            "FLAGSMITH_MANAGEMENT_KEY": "synthetic-test-key",
            "VULTUR_HTTP_TIMEOUT_SECONDS": "2.5",
            "UNRELATED": "ignored",
        })
        self.assertEqual(settings.flagsmith_base_url, "http://127.0.0.1:8000/")
        self.assertEqual(settings.http_timeout_seconds, 2.5)
        self.assertEqual(
            settings.flagsmith_management_key.get_secret_value(), "synthetic-test-key"
        )
        self.assertNotIn("flagsmith_management_key", settings.model_dump())
        self.assertNotIn("synthetic-test-key", settings.model_dump_json())
        self.assertNotIn("synthetic-test-key", repr(settings))

    def test_invalid_environment_values(self) -> None:
        for values in (
            {"FLAGSMITH_MANAGEMENT_KEY": ""},
            {"FLAGSMITH_MANAGEMENT_KEY": " "},
            {"FLAGSMITH_MANAGEMENT_KEY": "synthetic\rkey"},
            {"FLAGSMITH_MANAGEMENT_KEY": "synthetic\nkey"},
            {"VULTUR_HTTP_TIMEOUT_SECONDS": "not-a-number"},
            {"FLAGSMITH_BASE_URL": ""},
        ):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                load_settings(values)

    def test_error_text_does_not_echo_inputs(self) -> None:
        with self.assertRaises(ValidationError) as caught:
            Settings(flagsmith_base_url="http://user:synthetic-secret@localhost")
        self.assertNotIn("synthetic-secret", str(caught.exception))

    def test_unknown_model_field_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            Settings.model_validate({"unexpected": "value"})
