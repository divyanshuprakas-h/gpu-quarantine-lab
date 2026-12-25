#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
bash -n live.sh
sh run.sh test > "$tmp/replay.log" 2>&1 || { cat "$tmp/replay.log"; exit 1; }
cat "$tmp/replay.log"
python3 records.py < "$tmp/replay.log" > "$tmp/allocator.csv"
cmp allocator.csv "$tmp/allocator.csv"
sh run.sh -slot 3 -export > "$tmp/fixture.json"
python3 - "$tmp/fixture.json" <<'PY'
import json, sys
from pathlib import Path
if json.loads(Path(sys.argv[1]).read_text()) != json.loads(Path("fixture.json").read_text()):
    raise SystemExit("fixture.json differs from the Go exporter")
PY
python3 -m unittest -v
