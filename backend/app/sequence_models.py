"""Internal Candidate sequence representation; here there is no transition execution"""

import json
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Literal

from app.graph_models import StateTransition


@dataclass(frozen=True, slots=True)
class CandidateSequence:
    """An ordered graph path produced by the validated F09 generator."""
    
    initial_state_id: str
    transitions: tuple[StateTransition, ...]
    
    # A generated plan has not been executed or experimentally validated
    status: Literal["candidate"] = field(
        default="candidate",
        init=False,
    )
    
    @property
    def transition_count(self) -> int:
        return len(self.transitions)
    
    @property
    def target_state_id(self) -> str:
        if not self.transitions:
            return self.initial_state_id
        return self.transitions[-1].target_id
    
    @property
    def state_ids(self) -> tuple[str, ...]:
        # An ordered path contains its starting node and each reached node
        return (self.initial_state_id, ) + tuple(
            transition.target_id for transition in self.transitions
        )
    
    @property
    def sequence_id(self) -> str:
        # Operation order matters: A then B differs from B then A.
        operations = tuple(
            (
                transition.source_id,
                transition.target_id,
                transition.flag_id,
                transition.previous_value,
                transition.new_value,
            )
            for transition in self.transitions
        )
        payload = json.dumps(
            (self.initial_state_id, operations),
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
        digest = sha256(payload.encode("utf-8")).hexdigest()
        return f"sequence-v1-{digest}"
