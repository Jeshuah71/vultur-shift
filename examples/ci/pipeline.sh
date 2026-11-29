#!/bin/sh
# Portable CI runner; uses only existing local dependencies. No hosted minutes.
set -eu
sh scripts/local_quality_gate.sh
# In a real pipeline, use a NEW private directory supplied by the CI operator:
# sh scripts/controlled_release_gate.sh "$CI_PRIVATE_LAB" schema-first > result.json
# PYTHONPATH=backend backend/.venv/bin/python -B -m app.cli gate result.json \
#   --policy examples/ci/gate-policy.json
# Never use this controlled gate as authorization for production deployment.
