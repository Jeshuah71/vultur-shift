"""Reproduce controlled histories locally; optional persistent private directory."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.experiment_comparison import compare_experiments
from app.experiment_lab import SCENARIOS, ControlledExperimentLab
from app.state_generator import BooleanStateSpace
from app.state_graph import build_state_graph
from app.transition_coverage import summarize_transition_coverage


async def demonstrate(directory: Path):
    lab = ControlledExperimentLab(directory)
    records = tuple([await lab.run(name) for name in SCENARIOS])
    comparison = compare_experiments(*records)
    lab.history.save_comparison(comparison)
    coverage = summarize_transition_coverage(
        build_state_graph(BooleanStateSpace(records[0].flag_ids)), records
    )
    return {
        "mode": "controlled",
        "live_integration": "unverified",
        "experiments": [r.model_dump(mode="json") for r in records],
        "comparison": comparison.model_dump(mode="json"),
        "coverage": coverage.model_dump(mode="json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory",
        type=Path,
        help="Trusted private directory for persistent local evidence",
    )
    arguments = parser.parse_args()
    if arguments.directory is not None:
        result = asyncio.run(demonstrate(arguments.directory))
    else:
        with TemporaryDirectory(prefix="vultur-experiments-") as directory:
            result = asyncio.run(demonstrate(Path(directory)))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
