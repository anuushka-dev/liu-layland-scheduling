#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

python3 scheduling.py compare
python3 -m unittest -v
