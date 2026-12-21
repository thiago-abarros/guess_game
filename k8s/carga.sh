#!/bin/sh
set -eu
# Tráfego limitado a dois minutos, dentro do cluster.
kubectl -n guess run carga --image=busybox:1.37 --restart=Never --rm -i --command -- sh -c '
  for i in 1 2 3 4; do
    timeout 120 sh -c "while wget -qO /dev/null http://frontend/api/health; do :; done" &
  done
  wait
'
