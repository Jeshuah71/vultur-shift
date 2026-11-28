"""Reproducible actual cache measurements using temporary private databases."""

import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.consistency_models import ConsistencyRequest
from app.consistency_service import ConsistencyService
from app.experiment_lab import ControlledExperimentLab


async def demonstrate(directory: Path):
    lab = ControlledExperimentLab(directory)
    reports = [
        await ConsistencyService(lab).run(ConsistencyRequest(feature=feature))
        for feature in ("credit_limit", "policy_label", "lab_switch")
    ]
    if not all(r.outcome == "converged" and r.recovery == "verified" for r in reports):
        raise RuntimeError("Controlled consistency did not converge and restore")
    return {"reports": [r.model_dump(mode="json") for r in reports]}


def main():
    with TemporaryDirectory(prefix="vultur-consistency-") as directory:
        print(json.dumps(asyncio.run(demonstrate(Path(directory))), sort_keys=True))


if __name__ == "__main__":
    main()
