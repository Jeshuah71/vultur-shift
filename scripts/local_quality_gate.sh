#!/bin/sh
# Local-first: sequential suites avoid overloading a small development machine.
# Run from repository root. No deployment, credentials or external mutations.
set -eu
python_bin="${VULTUR_PYTHON:-backend/.venv/bin/python}"
"$python_bin" -B -m ruff check --no-cache backend/app backend/tests sandbox-app
(cd backend && .venv/bin/python -B -m unittest discover -s tests -q)
(cd sandbox-app && ../backend/.venv/bin/python -B -m unittest discover -s tests -q)
git diff --check
