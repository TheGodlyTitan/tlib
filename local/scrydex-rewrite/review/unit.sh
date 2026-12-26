#!/bin/bash
# Runs the unit suite in parallel parts and prints failures only.
cd "c:/Users/albie/OneDrive/Documents/Playground/scrydex-rewrite"
T="C:/Users/albie/AppData/Local/Temp/claude/s/797597096223/scratchpad/wrap"; rm -f "$T"/*.txt
for d in tests/unit/*/ ; do n=$(basename $d); [ $n = __pycache__ ] && continue
 .venv/Scripts/python -m pytest -q -p no:cacheprovider --tb=short $d > "$T/$n.txt" 2>&1 & done
.venv/Scripts/python -m pytest -q -p no:cacheprovider --tb=short tests/unit/*.py > "$T/top.txt" 2>&1 &
wait
for f in "$T"/*.txt; do l=$(tail -n 1 "$f"); echo "$(basename $f .txt): $l"; case "$l" in *failed*|*error*) sed -n '/FAILURES\|ERRORS/,$p' "$f" | cut -c1-170 | head -${1:-90};; esac; done
