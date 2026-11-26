"""Pure, bounded boolean state generation using only the standard library."""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from itertools import product

MAX_FLAGS = 10
MAX_CASES = 1024

# An application input bound, not a claim about Flagsmith's API limits.
MAX_FLAG_ID = (1 << 63) - 1


@dataclass(frozen=True, slots=True)
class ConfigurationState:
    """Canonical identifier/value pairs describing configuration only."""

    # Keeping identifiers coupled with values allows future finite-valued
    # domains to retain this structure. F05 generates booleans only.
    assignments: tuple[tuple[int, bool], ...]

    @property
    def state_id(self) -> str:
        # Canonical JSON preserves value types and ordering. Unlike hash(),
        # SHA-256 produces the same fingerprint across Python processes.
        payload = json.dumps(
            self.assignments,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
        digest = sha256(payload.encode("utf-8")).hexdigest()
        return f"state-v1-{digest}"


@dataclass(frozen=True, slots=True)
class BooleanStateSpace:
    """Validate and count immediately; enumerate states lazily."""

    flag_ids: tuple[int, ...]
    max_cases: int = MAX_CASES

    def __post_init__(self) -> None:
        # Require a finite immutable input; never consume an arbitrary iterator.
        if type(self.flag_ids) is not tuple:
            raise ValueError("Flag identifiers must be supplied as a tuple")

        # Check dimensions before copying, sorting or calculating large powers.
        if len(self.flag_ids) > MAX_FLAGS:
            raise ValueError("Too many selected flags")

        if type(self.max_cases) is not int or not 1 <= self.max_cases <= MAX_CASES:
            raise ValueError("Case budget must be an integer from 1 to 1024")

        if any(
            type(flag_id) is not int or not 1 <= flag_id <= MAX_FLAG_ID
            for flag_id in self.flag_ids
        ):
            raise ValueError("Flag identifiers must be positive signed-64-bit integers")

        if len(set(self.flag_ids)) != len(self.flag_ids):
            raise ValueError("Duplicate flag identifiers are not allowed")

        if self.state_count > self.max_cases:
            raise ValueError("State space exceeds the case budget")

        # Frozen dataclasses permit controlled normalization during construction.
        # Sorting makes caller selection order irrelevant to states and IDs.
        object.__setattr__(self, "flag_ids", tuple(sorted(self.flag_ids)))

    @property
    def state_count(self) -> int:
        return 1 << len(self.flag_ids)

    def __iter__(self) -> Iterator[ConfigurationState]:
        # product enumerates every combination without storing the full output.
        # False precedes True, so enumeration order is reproducible.
        for values in product((False, True), repeat=len(self.flag_ids)):
            yield ConfigurationState(
                assignments=tuple(zip(self.flag_ids, values, strict=True)),
            )
