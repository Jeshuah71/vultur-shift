#!/bin/sh
# Explicit operator-selected local output directory; never a deployment command.
# Usage: sh scripts/controlled_release_gate.sh /private/local/lab schema-first
set -eu
if [ "$#" -ne 2 ]; then
  echo 'usage: controlled_release_gate.sh PRIVATE_DIRECTORY schema-first|engine-first' >&2
  exit 2
fi
case "$2" in
  schema-first|engine-first) ;;
  *) echo 'unsupported controlled fixture' >&2; exit 2 ;;
esac
PYTHONPATH=backend:sandbox-app backend/.venv/bin/python -B -m app.cli \
  run-local --directory "$1" --scenario "bank-$2"
