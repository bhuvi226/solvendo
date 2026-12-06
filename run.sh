#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    echo "Usage: ./run.sh register_a.csv register_b.csv matches.csv"
    exit 1
fi

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1

PYTHON="$(command -v python3 || true)"
if [ -z "$PYTHON" ]; then
    echo "Python 3 is required. Install it before running."
    exit 1
fi

"$PYTHON" "$SCRIPT_DIR/reconciler.py" "$1" "$2" "$3"

if [ -f "$SCRIPT_DIR/check_format.py" ]; then
    "$PYTHON" "$SCRIPT_DIR/check_format.py" "$3"
fi
