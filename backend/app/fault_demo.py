"""Run the complete controlled fault-to-release workflow without a listener."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.experiment_comparison import compare_experiments
from app.experiment_diff import diff_experiments
from app.experiment_lab import ControlledExperimentLab
from app.failure_fingerprints import fingerprint_experiment
from app.fault_intelligence import FaultIntelligenceService
from app.release_service import ReleasePlanningService
from app.remote_config_testing import RemoteCandidate, RemoteConfigService


async def demonstrate(directory: Path):
    lab = ControlledExperimentLab(directory)
    safe = await lab.run("bank-schema-first")
    failing = await lab.run("bank-engine-first")
    faults, release = FaultIntelligenceService(lab), ReleasePlanningService(lab)
    fingerprint = fingerprint_experiment(failing)
    replay = await faults.replay(failing.experiment_id)
    minimized = await faults.minimize(failing.experiment_id)
    differences = diff_experiments(
        safe, failing, left_scenario=lab.scenarios[0], right_scenario=lab.scenarios[1]
    )
    plan = release.plan(
        [safe.experiment_id, failing.experiment_id],
        safe.initial_state_id,
        safe.final_state_id,
    )
    verified = await release.validate(plan.plan_id)
    exported = release.export(verified.plan_id)
    remote = await RemoteConfigService(lab).run(
        "credit_limit",
        (
            RemoteCandidate(kind="integer", value=2000),
            RemoteCandidate(kind="integer", value=4000),
        ),
    )
    if (
        safe.execution != "completed"
        or fingerprint.category != "failure"
        or replay.status != "reproduced"
        or verified.status != "validated"
    ):
        raise RuntimeError("Controlled workflow did not establish expected evidence")
    return {
        "mode": "controlled",
        "live_integration": "unverified",
        "experiments": [
            {
                "experiment_id": str(r.experiment_id),
                "scenario_id": r.scenario_id,
                "execution": r.execution,
                "recovery": r.recovery,
            }
            for r in (safe, failing)
        ],
        "comparison": compare_experiments(safe, failing).model_dump(mode="json"),
        "failure": fingerprint.model_dump(mode="json"),
        "replay": replay.model_dump(mode="json"),
        "minimization": minimized.model_dump(mode="json"),
        "diff_order_changed": differences.transition_order_changed,
        "release_plan": verified.model_dump(mode="json"),
        "risk": release.risk(verified.plan_id).model_dump(mode="json"),
        "export_bytes": len(exported.encode()),
        "remote_config": remote.model_dump(mode="json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    if args.directory is None:
        with TemporaryDirectory(prefix="vultur-fault-demo-") as directory:
            result = asyncio.run(demonstrate(Path(directory)))
    else:
        result = asyncio.run(demonstrate(args.directory))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
