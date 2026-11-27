"""Reusable Bank scenario declarations; no registration or execution."""

from app.scenario_baseline import ScenarioTarget
from app.scenario_configuration import ScenarioConfiguration
from app.scenario_models import ScenarioDefinition
from app.target_registry import RegisteredTarget

BANK_FLAG_NAMES = (
    "transaction_engine_v2",
    "ledger_schema_v2",
    "fraud_detection",
    "instant_transfers",
    "idempotency_guard",
    "balance_cache",
)


def build_bank_scenarios(
    target: RegisteredTarget,
    flag_ids: dict[str, int],
) -> tuple[ScenarioDefinition, ScenarioDefinition]:
    """Build schema-first and engine-first declarations from explicit IDs."""

    if type(target) is not RegisteredTarget:
        raise ValueError("A registered target record is required")
    if type(flag_ids) is not dict or len(flag_ids) != len(BANK_FLAG_NAMES):
        raise ValueError("Exactly six Bank flag mappings are required")
    if set(flag_ids) != set(BANK_FLAG_NAMES):
        raise ValueError("Bank flag mapping names do not match")

    # IDs must come from the chosen controlled setup or verified discovery.
    # Never guess live Flagsmith IDs from a feature's name or fixture order.
    ids = dict(flag_ids)
    binding = ScenarioTarget(
        target_id=target.id,
        registration=target.registration,
    )
    if (
        binding.registration.reset.path != "/reset"
        or binding.registration.observation.path != "/observe"
    ):
        raise ValueError("Bank fixtures require /reset and /observe contracts")

    # Existing models enforce strict positive IDs, uniqueness and bounds.
    configuration = ScenarioConfiguration(assignments=[
        {"flag_id": ids[name], "value": False}
        for name in BANK_FLAG_NAMES
    ])

    baseline_assertions = [
        {
            "kind": "status",
            "assertion_id": "baseline-status",
            "expected": 200,
        },
        {
            "kind": "json_value",
            "assertion_id": "baseline-fixture",
            "path": ["fixture"],
            "expected": "bank-v1",
        },
    ]
    for name in BANK_FLAG_NAMES:
        baseline_assertions.append({
            "kind": "json_value",
            "assertion_id": f"baseline-{name}",
            "path": ["flags", name],
            "expected": False,
        })

    def build(
        scenario_id: str,
        first_two: tuple[str, str],
    ) -> ScenarioDefinition:
        order = first_two + BANK_FLAG_NAMES[2:]
        steps: list[dict] = []

        for name in order:
            steps.append({
                "kind": "configuration",
                "step_id": f"enable-{name}",
                "change": {
                    "flag_id": ids[name],
                    "previous_value": False,
                    "new_value": True,
                },
            })

        steps.extend([
            {
                "kind": "http",
                "operation_id": "transfer",
                "method": "POST",
                "path": "/transactions",
                "body_fields": [
                    {"name": "source", "value": "alice"},
                    {"name": "destination", "value": "bob"},
                    {"name": "amount_cents", "value": 1000},
                    {"name": "idempotency_key", "value": "demo-transfer"},
                ],
                "expectations": {"assertions": [{
                    "kind": "status",
                    "assertion_id": "transfer-status",
                    "expected": 200,
                }]},
            },
            {
                "kind": "http",
                "operation_id": "observe-final",
                "method": "GET",
                "path": "/observe",
                "expectations": {"assertions": [{
                    "kind": "status",
                    "assertion_id": "observation-status",
                    "expected": 200,
                }]},
            },
        ])

        return ScenarioDefinition.model_validate({
            "scenario_id": scenario_id,
            "target": binding.model_dump(),
            "baseline": {
                "fixture_id": "bank-v1",
                "configuration": configuration.model_dump(),
                "observation_expectations": {
                    "assertions": baseline_assertions,
                },
            },
            "program": {"steps": steps},
            "invariants": [{
                "kind": "bank_consistency",
                "invariant_id": "bank-ledger",
                "observation_operation_id": "observe-final",
                "expected_total_cents": 150000,
            }],
        })

    # Matching inputs isolate activation order as the intended difference.
    # Both scenarios demand correct business behavior. The defective history
    # is expected to violate that demand when a future runner executes it.
    return (
        build(
            "bank-schema-first",
            ("ledger_schema_v2", "transaction_engine_v2"),
        ),
        build(
            "bank-engine-first",
            ("transaction_engine_v2", "ledger_schema_v2"),
        ),
    )
