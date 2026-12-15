#!/bin/bash
# Copy the app from this checkout to the machine that runs it.
# Usage: ./deploy.sh [host:directory]
set -e
cd "$(dirname "$0")"
rsync -a --delete --exclude .git --exclude __pycache__ --exclude docs ./ \
    "${1:-felipe:/work/users/jost/plasim-lab/app/}"
