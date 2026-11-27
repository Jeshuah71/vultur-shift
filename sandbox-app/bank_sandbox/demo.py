"""Reproduce the HTTP demonstration in temporary SQLite files, without a server."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from fastapi.testclient import TestClient

from bank_sandbox.main import create_app

TRANSFER = {
    "source": "alice",
    "destination": "bob",
    "amount_cents": 1000,
    "idempotency_key": "demo-transfer",
}
SAFE_ORDER = ("ledger_schema_v2", "transaction_engine_v2")
UNSAFE_ORDER = tuple(reversed(SAFE_ORDER))


def run_sequence(path: Path, order: tuple[str, ...]) -> dict[str, Any]:
    with TestClient(create_app(path), base_url="http://127.0.0.1:8003") as client:
        response = client.post("/reset", json={})
        response.raise_for_status()
        baseline = response.json()
        # Matched workload and all six final values; only the first two flag
        # changes differ in order. No transfer occurs in an intermediate state.
        for name in (
            *order,
            "fraud_detection",
            "instant_transfers",
            "idempotency_guard",
            "balance_cache",
        ):
            client.post(
                "/flags", json={"name": name, "enabled": True}
            ).raise_for_status()
        client.post("/transactions", json=TRANSFER).raise_for_status()
        outcome = client.get("/observe").json()
    # Reopen the DB through a new application to prove the outcome is durable,
    # rather than an artifact of a Python object's cache or a crafted response.
    with TestClient(create_app(path), base_url="http://127.0.0.1:8003") as client:
        reopened = client.get("/observe").json()
    if outcome != reopened:
        raise AssertionError("Persistent outcome changed after reopen")
    return {"order": list(order), "baseline": baseline, "outcome": outcome}


def demonstrate(directory: Path) -> dict[str, Any]:
    safe = run_sequence(directory / "safe.sqlite3", SAFE_ORDER)
    unsafe = run_sequence(directory / "unsafe.sqlite3", UNSAFE_ORDER)
    same_baseline = safe["baseline"] == unsafe["baseline"]
    same_final_flags = safe["outcome"]["flags"] == unsafe["outcome"]["flags"]
    divergent_ledger = safe["outcome"]["ledger"] != unsafe["outcome"]["ledger"]
    if not (
        same_baseline
        and same_final_flags
        and divergent_ledger
        and safe["outcome"]["consistent"]
        and not unsafe["outcome"]["consistent"]
    ):
        raise AssertionError("History-dependent demonstration did not reproduce")
    return {
        "same_baseline": same_baseline,
        "same_final_flags": same_final_flags,
        "divergent_persistent_ledger": divergent_ledger,
        "safe": safe,
        "unsafe": unsafe,
        "flagsmith_integration": "not_performed",
    }


if __name__ == "__main__":
    with TemporaryDirectory(prefix="vultur-bank-demo-") as directory:
        print(json.dumps(demonstrate(Path(directory)), indent=2, sort_keys=True))
