"""Small SQLite simulation, deliberately containing defect BANK-HISTORY-001."""

import os
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from bank_sandbox.flags import MockFlagEvaluator, evaluate_flags
from bank_sandbox.models import FLAG_NAMES, FlagChange, Transfer

APPLICATION_ID = 0x5653424B
FIXTURES = (("alice", 100_000), ("bob", 50_000))
MAX_TRANSACTIONS = 1000


class BankError(Exception):
    def __init__(self, code: str, status: int = 409) -> None:
        self.code = code
        self.status = status
        super().__init__(code)


class BankStore:
    def __init__(self, path: Path) -> None:
        self.path = path.absolute()
        # Refuse symlinks/public files. The path is server-owned, never HTTP input.
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            metadata = self.path.lstat()
            if (
                not stat.S_ISREG(metadata.st_mode)
                or metadata.st_uid != os.getuid()
                or metadata.st_mode & 0o077
            ):
                raise BankError("unsafe_database", 503) from None
        else:
            os.close(fd)
        with self._connection(write=True) as db:
            marker = db.execute("PRAGMA application_id").fetchone()[0]
            tables = db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            # Never initialize/reset a backend recovery database or unrelated DB.
            if marker != APPLICATION_ID and (marker != 0 or tables):
                raise BankError("not_a_bank_database", 503)
            if marker == APPLICATION_ID:
                if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                    raise BankError("unsupported_bank_schema", 503)
                return
            for statement in (
                "CREATE TABLE accounts (id TEXT PRIMARY KEY, opening INTEGER NOT NULL, "
                "balance INTEGER NOT NULL CHECK(balance>=0), cached INTEGER NOT NULL)",
                "CREATE TABLE flags (name TEXT PRIMARY KEY, enabled INTEGER NOT NULL)",
                "CREATE TABLE metadata (name TEXT PRIMARY KEY, value INTEGER NOT NULL)",
                "CREATE TABLE transfers (id INTEGER PRIMARY KEY, "
                "request_key TEXT NOT NULL, "
                "source TEXT NOT NULL REFERENCES accounts(id), "
                "destination TEXT NOT NULL REFERENCES accounts(id), "
                "amount INTEGER NOT NULL CHECK(amount>0), status TEXT NOT NULL)",
                "CREATE TABLE ledger (id INTEGER PRIMARY KEY, "
                "transfer_id INTEGER NOT NULL REFERENCES transfers(id), "
                "account_id TEXT NOT NULL REFERENCES accounts(id), "
                "delta INTEGER NOT NULL, schema_version INTEGER NOT NULL)",
                "CREATE INDEX transfer_keys ON transfers(request_key)",
            ):
                db.execute(statement)
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute("PRAGMA user_version=1")
            self._fixtures(db)

    @contextmanager
    def _connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=1.0, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            # One transaction encloses flag evaluation, idempotency, balance
            # checks and postings. BEGIN IMMEDIATE serializes competing writers.
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _fixtures(db: sqlite3.Connection) -> None:
        db.executemany(
            "INSERT INTO accounts VALUES (?, ?, ?, ?)",
            [(name, amount, amount, amount) for name, amount in FIXTURES],
        )
        db.executemany("INSERT INTO flags VALUES (?, 0)", [(n,) for n in FLAG_NAMES])
        db.execute("INSERT INTO metadata VALUES ('writer_schema', 1)")

    @staticmethod
    def _flags(db: sqlite3.Connection) -> dict[str, bool]:
        return evaluate_flags(
            MockFlagEvaluator(
                {
                    row["name"]: bool(row["enabled"])
                    for row in db.execute("SELECT name, enabled FROM flags")
                }
            )
        )

    def reset(self) -> dict[str, Any]:
        """Reset application data AND mock flags, never a Flagsmith environment."""
        with self._connection(write=True) as db:
            for table in ("ledger", "transfers", "accounts", "flags", "metadata"):
                db.execute(f"DELETE FROM {table}")
            self._fixtures(db)
            return self._observe(db)

    def reset_if_pristine(self) -> dict[str, Any]:
        """Reset only a verified fresh all-false fixture, atomically.

        Controlled F10 must not use unconditional reset to bypass its flag
        journal. This reset changes no configuration values and refuses any
        prior workload or concurrent flag edit inside the same write lock.
        """
        with self._connection(write=True) as db:
            flags = db.execute("SELECT name, enabled FROM flags").fetchall()
            accounts = db.execute(
                "SELECT id, opening, balance, cached FROM accounts ORDER BY id"
            ).fetchall()
            writer = db.execute(
                "SELECT value FROM metadata WHERE name='writer_schema'"
            ).fetchone()
            if (
                len(flags) != len(FLAG_NAMES)
                or {row["name"] for row in flags} != set(FLAG_NAMES)
                or any(
                    type(row["enabled"]) is not int or row["enabled"] != 0
                    for row in flags
                )
                or [tuple(row) for row in accounts]
                != [(name, amount, amount, amount) for name, amount in FIXTURES]
                or writer is None
                or writer[0] != 1
                or db.execute("SELECT COUNT(*) FROM transfers").fetchone()[0]
                or db.execute("SELECT COUNT(*) FROM ledger").fetchone()[0]
            ):
                raise BankError("baseline_conflict", 409)
            for table in ("ledger", "transfers", "accounts", "flags", "metadata"):
                db.execute(f"DELETE FROM {table}")
            self._fixtures(db)
            return self._observe(db)

    @staticmethod
    def _write_flag(
        db: sqlite3.Connection,
        change: FlagChange,
        before: dict[str, bool],
    ) -> None:
        """Apply a flag update inside the caller's existing transaction."""

        updated = db.execute(
            "UPDATE flags SET enabled=? WHERE name=?",
            (int(change.enabled), change.name),
        )
        if updated.rowcount != 1:
            raise BankError("invalid_flag_state", 503)

        if (
            change.name == "transaction_engine_v2"
            and change.enabled
            and not before[change.name]
        ):
            # Writer initialization is a persistent side effect of enabling
            # the engine. It must commit atomically with the flag update.
            initialized = db.execute(
                "UPDATE metadata SET value=? WHERE name='writer_schema'",
                (2 if before["ledger_schema_v2"] else 1,),
            )
            if initialized.rowcount != 1:
                raise BankError("invalid_writer_state", 503)

        # INTENTIONAL BANK-HISTORY-001:
        # Enabling ledger_schema_v2 does not migrate an existing writer.
        # Preserving this behavior keeps the history-dependent defect.

    def change_flag(self, change: FlagChange) -> dict[str, Any]:
        """Preserve the existing unconditional mock flag operation."""

        change = FlagChange.model_validate(change.model_dump())
        with self._connection(write=True) as db:
            before = self._flags(db)
            self._write_flag(db, change, before)
            return self._observe(db)

    def compare_and_set_flag(
        self,
        change: FlagChange,
        *,
        expected_enabled: bool,
    ) -> dict[str, Any]:
        """Update only when the current flag matches the expected value."""

        # Python considers True == 1. An expected flag value must instead
        # be an actual Boolean, never an integer or coerced string.
        if type(expected_enabled) is not bool:
            raise BankError("invalid_flag_expectation", 400)

        # Revalidate even an existing model: model_construct/model_copy
        # can bypass ordinary Pydantic validation.
        change = FlagChange.model_validate(change.model_dump())

        # BEGIN IMMEDIATE acquires SQLite's writer reservation BEFORE
        # reading. Other SQLite writers cannot change the flag between
        # this comparison and our commit, including in other processes.
        with self._connection(write=True) as db:
            row = db.execute(
                "SELECT enabled FROM flags WHERE name=?",
                (change.name,),
            ).fetchone()

            if (
                row is None
                or type(row["enabled"]) is not int
                or row["enabled"] not in (0, 1)
            ):
                raise BankError("invalid_flag_state", 503)

            if bool(row["enabled"]) is not expected_enabled:
                # Raising inside _connection rolls back the transaction.
                # Neither the flag nor writer metadata is modified.
                raise BankError("configuration_conflict", 409)

            before = self._flags(db)
            self._write_flag(db, change, before)

            # This returned observation is an acknowledgment snapshot.
            # The runner still needs a separate fresh read after commit.
            return self._observe(db)

    def transfer(self, request: Transfer) -> dict[str, Any]:
        request = Transfer.model_validate(request.model_dump())
        with self._connection(write=True) as db:
            flags = self._flags(db)
            if flags["idempotency_guard"]:
                previous = db.execute(
                    "SELECT * FROM transfers WHERE request_key=? ORDER BY id LIMIT 1",
                    (request.idempotency_key,),
                ).fetchone()
                if previous is not None:
                    if (
                        previous["source"],
                        previous["destination"],
                        previous["amount"],
                    ) != (
                        request.source,
                        request.destination,
                        request.amount_cents,
                    ):
                        raise BankError("idempotency_conflict")
                    return self._receipt(previous, replayed=True)
            if (
                db.execute("SELECT count(*) FROM transfers").fetchone()[0]
                >= MAX_TRANSACTIONS
            ):
                raise BankError("transaction_capacity", 429)
            limit = 100_000 if flags["transaction_engine_v2"] else 50_000
            if request.amount_cents > limit:
                raise BankError("engine_transfer_limit", 422)
            if flags["fraud_detection"] and request.amount_cents > 20_000:
                raise BankError("synthetic_fraud_rejected", 422)
            balance = db.execute(
                "SELECT balance FROM accounts WHERE id=?", (request.source,)
            ).fetchone()[0]
            reserved = db.execute(
                "SELECT coalesce(sum(amount),0) FROM transfers "
                "WHERE source=? AND status='pending'",
                (request.source,),
            ).fetchone()[0]
            if balance - reserved < request.amount_cents:
                raise BankError("insufficient_funds")
            cursor = db.execute(
                "INSERT INTO transfers(request_key,source,destination,amount,status) "
                "VALUES (?,?,?,?, 'pending')",
                (
                    request.idempotency_key,
                    request.source,
                    request.destination,
                    request.amount_cents,
                ),
            )
            transfer_id = cursor.lastrowid
            if flags["instant_transfers"]:
                self._post(db, transfer_id, flags)
            row = db.execute(
                "SELECT * FROM transfers WHERE id=?", (transfer_id,)
            ).fetchone()
            return self._receipt(row, replayed=False)

    @staticmethod
    def _receipt(row: sqlite3.Row, *, replayed: bool) -> dict[str, Any]:
        return {
            "id": row["id"],
            "idempotency_key": row["request_key"],
            "source": row["source"],
            "destination": row["destination"],
            "amount_cents": row["amount"],
            "status": row["status"],
            "replayed": replayed,
        }

    @staticmethod
    def _post(db: sqlite3.Connection, transfer_id: int, flags: dict[str, bool]) -> None:
        row = db.execute(
            "SELECT * FROM transfers WHERE id=?", (transfer_id,)
        ).fetchone()
        if row["status"] != "pending":
            return
        writer_schema = db.execute(
            "SELECT value FROM metadata WHERE name='writer_schema'"
        ).fetchone()[0]
        schema = 2 if flags["ledger_schema_v2"] else 1
        incompatible = (
            flags["transaction_engine_v2"] and schema == 2 and writer_schema == 1
        )
        for account, delta in (
            (row["source"], -row["amount"]),
            (row["destination"], row["amount"]),
        ):
            db.execute(
                "UPDATE accounts SET balance=balance+?, cached=cached+? WHERE id=?",
                (delta, delta, account),
            )
            # INTENTIONAL defect: stale legacy writer loses the debit posting in
            # v2 mode. The SQL transaction succeeds; business invariants fail.
            # Atomicity prevents partial SQL commits, not faulty business logic.
            if not (incompatible and delta < 0):
                db.execute(
                    "INSERT INTO ledger(transfer_id,account_id,delta,schema_version) "
                    "VALUES (?,?,?,?)",
                    (transfer_id, account, delta, schema),
                )
        db.execute("UPDATE transfers SET status='posted' WHERE id=?", (transfer_id,))

    def settle(self) -> dict[str, Any]:
        with self._connection(write=True) as db:
            flags = self._flags(db)
            pending = db.execute(
                "SELECT id FROM transfers WHERE status='pending' ORDER BY id"
            ).fetchall()
            for row in pending:
                self._post(db, row["id"], flags)
            return {"settled": len(pending), "observation": self._observe(db)}

    def observe(self) -> dict[str, Any]:
        with self._connection() as db:
            return self._observe(db)

    def _observe(self, db: sqlite3.Connection) -> dict[str, Any]:
        flags = self._flags(db)
        accounts = []
        for row in db.execute("SELECT * FROM accounts ORDER BY id"):
            ledger_balance = (
                row["opening"]
                + db.execute(
                    "SELECT coalesce(sum(delta),0) FROM ledger WHERE account_id=?",
                    (row["id"],),
                ).fetchone()[0]
            )
            accounts.append(
                {
                    "id": row["id"],
                    "balance_cents": row["balance"],
                    "visible_balance_cents": row["cached"]
                    if flags["balance_cache"]
                    else row["balance"],
                    "cached_balance_cents": row["cached"],
                    "ledger_balance_cents": ledger_balance,
                }
            )
        ledger = [dict(row) for row in db.execute("SELECT * FROM ledger ORDER BY id")]
        transfers = [
            dict(row) for row in db.execute("SELECT * FROM transfers ORDER BY id")
        ]
        # Independent checks reconstruct expected postings from transaction
        # facts. A zero global sum alone could hide offsetting account errors.
        postings_match = True
        for row in transfers:
            actual = sorted(
                (entry["account_id"], entry["delta"])
                for entry in ledger
                if entry["transfer_id"] == row["id"]
            )
            expected = sorted(
                ((row["source"], -row["amount"]), (row["destination"], row["amount"]))
            )
            if actual != (expected if row["status"] == "posted" else []):
                postings_match = False
        checks = {
            "balance_conservation": sum(a["balance_cents"] for a in accounts)
            == 150_000,
            "ledger_conservation": sum(e["delta"] for e in ledger) == 0,
            "account_ledger_agreement": all(
                a["balance_cents"] == a["ledger_balance_cents"] for a in accounts
            ),
            "transaction_postings": postings_match,
            "cache_agreement": all(
                a["balance_cents"] == a["cached_balance_cents"] for a in accounts
            ),
            "nonnegative_balances": all(a["balance_cents"] >= 0 for a in accounts),
        }
        return {
            "sandbox": True,
            "fixture": "bank-v1",
            "evaluation_mode": "mock",
            "flags": flags,
            "writer_schema": db.execute(
                "SELECT value FROM metadata WHERE name='writer_schema'"
            ).fetchone()[0],
            "accounts": accounts,
            "transfers": transfers,
            "ledger": ledger,
            "checks": checks,
            "consistent": all(checks.values()),
            "intentional_defect": "BANK-HISTORY-001",
        }
