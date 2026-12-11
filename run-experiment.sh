#!/usr/bin/env bash
set -euo pipefail

# Parâmetros gerais da simulação
INPUT_OPT1="config-mina-1.dat"
INPUT_OPT2="config-mina-2.dat"
WASTE_ORE_OPT1=1.5
WASTE_ORE_OPT2=1.5
HORIZON=6
REPLICATIONS=500
SEED_OPT1=12345
SEED_OPT2=67890
PAYLOAD=240

# Arquivos de saída e nível de confiança
OUT_OPT1="result-mina-1.csv"
OUT_OPT2="result-mina-2.csv"
CONFLEVEL=0.95

chmod +x mine-sim.py mine-stats.py

echo "Executando simulação da Alternativa 1..."
python3 mine-sim.py \
  --input "${INPUT_OPT1}" \
  --wasteoreration "${WASTE_ORE_OPT1}" \
  --horizon "${HORIZON}" \
  --replication "${REPLICATIONS}" \
  --seed "${SEED_OPT1}" \
  --payload "${PAYLOAD}" \
  --output "${OUT_OPT1}"

echo "Executando simulação da Alternativa 2..."
python3 mine-sim.py \
  --input "${INPUT_OPT2}" \
  --wasteoreration "${WASTE_ORE_OPT2}" \
  --horizon "${HORIZON}" \
  --replication "${REPLICATIONS}" \
  --seed "${SEED_OPT2}" \
  --payload "${PAYLOAD}" \
  --output "${OUT_OPT2}"

echo "Executando análise estatística..."
Rscript mine-stats.py \
  --opt1 "${OUT_OPT1}" \
  --opt2 "${OUT_OPT2}" \
  --conflevel "${CONFLEVEL}"
