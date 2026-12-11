#!/bin/bash

if [ -z "$1" ]; then
  echo "Usage: $0 <module_name> [args...]"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODULE_NAME="$1"
shift
MODULE_NAME_CAPITALIZED="$(tr '[:lower:]' '[:upper:]' <<< "${MODULE_NAME:0:1}")${MODULE_NAME:1}"

PYTHON_FILE="${SCRIPT_DIR}/src/socialModules/module${MODULE_NAME_CAPITALIZED}.py"
OUTPUT_FILE="/tmp/${MODULE_NAME}.txt"

if [ ! -f "$PYTHON_FILE" ]; then
  echo "Error: Module file not found at $PYTHON_FILE"
  exit 1
fi

PYTHON_BIN="python3"
if [ -x "${SCRIPT_DIR}/.venv/bin/python3" ]; then
  PYTHON_BIN="${SCRIPT_DIR}/.venv/bin/python3"
fi

PYTHONPATH="${SCRIPT_DIR}/src${PYTHONPATH:+:$PYTHONPATH}" "$PYTHON_BIN" "$PYTHON_FILE" "$@" 2>&1 | tee "$OUTPUT_FILE"
exit "${PIPESTATUS[0]}"
