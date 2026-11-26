"""Pure graoh representations; no transition execution or external services."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Literal

from app.state_generator import ConfigurationState


@dataclass(frozen=True, slots=True)
class StateTransition:
    """One possible directed change between two configuration states."""

    source_id: str
    target_id: str
    flag_id: int
    previous_value: bool
    new_value: bool

    # Construction cannot label an unexecuted transition as verified.
    status: Literal["possible"] = field(default="possible", init=False)

    @property
    def edge_id(self) -> str:
        # Direction matters: A -> B and B -> A are different edges.
        return f"{self.source_id}->{self.target_id}"


@dataclass(frozen=True, slots=True)
class StateGraph:
    """Internal graph output; the builder will validate and freeze its maps."""

    flag_ids: tuple[int, ...]

    # Hash-map lookup finds a node directly from its existing F05 identifier.
    nodes: Mapping[str, ConfigurationState]

    # An adjacency list stores the outgoing transitions for each node.
    # The builder will use read-only maps containing immutable edge tuples.
    adjacency: Mapping[str, tuple[StateTransition, ...]]

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return sum(len(outgoing) for outgoing in self.adjacency.values())

    def iter_edges(self) -> Iterator[StateTransition]:
        """Visit edges without allocating another complete edge collection."""
        for outgoing in self.adjacency.values():
            yield from outgoing