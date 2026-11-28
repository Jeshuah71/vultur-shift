"""Explicit opt-in controlled laboratory server, bound to loopback only."""

import argparse
from pathlib import Path

import uvicorn

from app.experiment_lab import ControlledExperimentLab
from app.main import app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    arguments = parser.parse_args()
    app.state.experiment_lab = ControlledExperimentLab(
        arguments.directory, registry=app.state.target_registry
    )
    uvicorn.run(app, host="127.0.0.1", port=8002, workers=1)


if __name__ == "__main__":
    main()
