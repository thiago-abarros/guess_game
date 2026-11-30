#!/bin/sh
port=${1:-${HTTP_PORT:-3000}}
if [ "$port" = 0 ]; then
    echo 'O Docker atribuiu uma porta dinâmica. Consulte os endereços com make urls.'
    exit 0
fi
base="http://localhost:$port"
printf '%s\n' \
    "Início          $base/" \
    "Criar partida   $base/maker" \
    "Dar um palpite  $base/breaker" \
    "Saúde da API    $base/api/health" \
    "Criar via API   POST $base/api/create" \
    "Palpite via API POST $base/api/guess/{game_id}"
