"""Pure constraint evaluation; preserves rejected states without executing them."""

from dataclasses import dataclass

from app.constraint_models import ConstraintSet
from app.pairwise_coverage import PairInteraction, verify_pairwise_coverage
from app.state_generator import BooleanStateSpace, ConfigurationState


@dataclass(frozen=True, slots=True)
class StateValidation:
    state: ConfigurationState
    satisfied_constraints: tuple[str, ...]
    violated_constraints: tuple[str, ...]

    @property
    def is_valid(self) -> bool:
        # Valid means satisfies the declared rules, not experimentally safe.
        return not self.violated_constraints


@dataclass(frozen=True, slots=True)
class ConstraintResult:
    evaluations: tuple[StateValidation, ...]
    feasible_state_ids: frozenset[str]
    feasible_pairs: frozenset[PairInteraction]
    impossible_pairs: frozenset[PairInteraction]

    @property
    def total_state_count(self) -> int:
        return len(self.evaluations)

    @property
    def feasible_state_count(self) -> int:
        return len(self.feasible_state_ids)

    @property
    def rejected_state_count(self) -> int:
        return self.total_state_count - self.feasible_state_count

    @property
    def feasible_pair_count(self) -> int:
        return len(self.feasible_pairs)

    @property
    def impossible_pair_count(self) -> int:
        return len(self.impossible_pairs)

    @property
    def valid_states(self) -> tuple[ConfigurationState, ...]:
        return tuple(row.state for row in self.evaluations if row.is_valid)

    @property
    def invalid_states(self) -> tuple[ConfigurationState, ...]:
        # Retain rejected configurations for future authorized negative testing.
        return tuple(row.state for row in self.evaluations if not row.is_valid)


class ConstraintEngine:
    def __init__(
        self,
        space: BooleanStateSpace,
        constraints: ConstraintSet,
    ) -> None:
        if type(space) is not BooleanStateSpace:
            raise ValueError("A BooleanStateSpace is required")
        if type(constraints) is not ConstraintSet:
            raise ValueError("A ConstraintSet is required")

        self._space = BooleanStateSpace(
            space.flag_ids,
            max_cases=space.max_cases,
        )
        validated = ConstraintSet.model_validate(constraints.model_dump())
        self._rules = tuple(sorted(validated.rules, key=lambda rule: rule.rule_id))

        known_flags = set(self._space.flag_ids)
        if any(
            condition.flag_id not in known_flags
            for rule in self._rules
            for condition in rule.conditions
        ):
            raise ValueError("A constraint references an unknown selected flag")

    def evaluate(self, state: ConfigurationState) -> StateValidation:
        """Validate a canonical state, then evaluate every declared rule."""

        # F05 dataclasses do not validate arbitrary direct construction.
        # Check shape, ordering and exact Boolean types before evaluating.
        if type(state) is not ConfigurationState:
            raise ValueError("A ConfigurationState is required")

        if (
            type(state.assignments) is not tuple
            or len(state.assignments) != len(self._space.flag_ids)
        ):
            raise ValueError("State assignments do not match the selected flags")

        for flag_id, assignment in zip(
            self._space.flag_ids, state.assignments, strict=True
        ):
            if (
                type(assignment) is not tuple
                or len(assignment) != 2
                or type(assignment[0]) is not int
                or assignment[0] != flag_id
                or type(assignment[1]) is not bool
            ):
                raise ValueError("State assignments must be canonical Booleans")

        values = dict(state.assignments)
        satisfied: list[str] = []
        violated: list[str] = []

        for rule in self._rules:
            # Each condition is a predicate. all() short-circuits when a
            # condition fails, so that forbidden combination cannot match.
            matches_forbidden = all(
                values[condition.flag_id] is condition.value
                for condition in rule.conditions
            )

            # NOT(all conditions match) satisfies a forbid rule.
            # Evaluate every rule so simultaneous violations are all reported.
            if matches_forbidden:
                violated.append(rule.rule_id)
            else:
                satisfied.append(rule.rule_id)

        return StateValidation(
            state=state,
            satisfied_constraints=tuple(satisfied),
            violated_constraints=tuple(violated),
        )

    def filter_states(self) -> ConstraintResult:
        """Evaluate bounded F05 states without permanently discarding any."""

        # N states, R rules and at most n conditions per rule:
        # evaluation costs O(N * R * n), plus pair verification O(N * n²).
        evaluations = tuple(self.evaluate(state) for state in self._space)
        feasible_ids = frozenset(
            row.state.state_id for row in evaluations if row.is_valid
        )

        # Reuse the independent F07 verifier for actual feasible denominators.
        # No selected tests are claimed here: this only establishes feasibility.
        unrestricted = verify_pairwise_coverage(self._space, frozenset())
        feasible = verify_pairwise_coverage(
            self._space,
            frozenset(),
            included_state_ids=feasible_ids,
        )

        return ConstraintResult(
            evaluations=evaluations,
            feasible_state_ids=feasible_ids,
            feasible_pairs=feasible.required_pairs,
            impossible_pairs=unrestricted.required_pairs - feasible.required_pairs,
        )

