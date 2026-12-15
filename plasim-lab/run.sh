#!/bin/bash
# Start the PlaSim lab web app (localhost only). Usage: ./run.sh [port]
# PLASIMLAB_PYTHON selects the Python interpreter (default: the plasimlab conda env).
cd "$(dirname "$0")"
PY=${PLASIMLAB_PYTHON:-/work/users/jost/miniforge3/envs/plasimlab/bin/python}
exec "$PY" -m plasimlab.app "${1:-8321}"
