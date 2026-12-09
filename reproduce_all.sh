#!/usr/bin/env bash
# Regenerate every result, figure and the report's numbers sheet from scratch (about 10-12 minutes).
# The real-LLM scripts are NOT run here (they need an API key and cost money): see README.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
echo "[1/7] tests";                       python3 -m unittest discover -s tests 2>&1 | tail -3
echo "[2/7] reimplementation vs paper";   python3 compare_to_paper.py     > /dev/null
echo "[3/7] first disclosure experiments"; python3 experiments.py          > /dev/null
echo "[4/7] controls experiments";        python3 experiments_controls.py  > /dev/null
echo "[5/7] tradeoff study";              python3 tradeoff_study.py        > /dev/null
echo "[6/7] stress test";                 python3 stress_attack.py         > /dev/null
echo "[7/7] report assets";               python3 make_report_assets.py
echo "done. See results/ and report_assets/"
