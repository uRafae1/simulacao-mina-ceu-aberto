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

DINAMIC_FLAG=()
case "${1:-}" in
  "")
    ;;
  --dinamic)
    DINAMIC_FLAG+=(--dinamic)
    shift
    ;;
  --help|-h)
    echo "Uso: ./run-single.sh [--dinamic]"
    echo "Sem opção, executa uma vez com alocação fixa; --dinamic ativa o MTSCT."
    exit 0
    ;;
  *)
    echo "Opção desconhecida: $1" >&2
    echo "Uso: ./run-single.sh [--dinamic]" >&2
    exit 2
    ;;
esac

if (($# > 0)); then
  echo "Argumento inesperado: $1" >&2
  echo "Uso: ./run-single.sh [--dinamic]" >&2
  exit 2
fi


echo "Executando simulação da Alternativa 1..."
python3 mine-sim.py \
  --input "${INPUT_OPT1}" \
  --wasteoreration "${WASTE_ORE_OPT1}" \
  --horizon "${HORIZON}" \
  --replication "${REPLICATIONS}" \
  --seed "${SEED_OPT1}" \
  --payload "${PAYLOAD}" \
  --output "${OUT_OPT1}" \
  --tracing "${TRACE_FILE}" \
  "${DINAMIC_FLAG[@]}"

