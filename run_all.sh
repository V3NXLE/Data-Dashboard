#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 1_generate_data.py
python3 2_clean_and_load.py
Rscript 3_model_and_simulate.R
python3 4_dashboard.py
