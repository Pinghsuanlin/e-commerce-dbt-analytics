# run this file with bash

#!/usr/bin/env bash 
# Extract: download the Olist CSVs from Kaggle into data/raw.
set -euo pipefail

RAW_DIR="${1:-data/raw}"
mkdir -p "$RAW_DIR"

if [ -z "${KAGGLE_USERNAME:-}" ] || [ -z "${KAGGLE_KEY:-}" ]; then
  echo "Set KAGGLE_USERNAME and KAGGLE_KEY first (Codespaces secrets)." >&2
  exit 1
fi

kaggle datasets download -d olistbr/brazilian-ecommerce -p "$RAW_DIR" --unzip --force
ls -1 "$RAW_DIR"/*.csv | wc -l