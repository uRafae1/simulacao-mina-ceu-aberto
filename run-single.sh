#!/usr/bin/env bash
set -euo pipefail

# Parâmetros gerais da simulação
INPUT_OPT1="config-mina-5.dat"
WASTE_ORE_OPT1=1.5
HORIZON=6
REPLICATIONS=1
SEED_OPT1=12345
PAYLOAD=240
TRACE_FILE="log-events-mine.dat"

# Arquivos de saída e nível de confiança
OUT_OPT1="result-single.csv"
CONFLEVEL=0.95


echo "Executando simulação da Alternativa 1..."
python3 mine-sim.py \
  --input "${INPUT_OPT1}" \
  --wasteoreration "${WASTE_ORE_OPT1}" \
  --horizon "${HORIZON}" \
  --replication "${REPLICATIONS}" \
  --seed "${SEED_OPT1}" \
  --payload "${PAYLOAD}" \
  --output "${OUT_OPT1}" \
  --tracing "${TRACE_FILE}"

