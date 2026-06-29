#!/bin/bash
# run.sh - atalho para rodar as analises do projeto
# Uso: bash run.sh [dia|replicas|anual|warmup|validacao|cenarios]
COMANDO="${1:-anual}"
python3 main.py "$COMANDO"
