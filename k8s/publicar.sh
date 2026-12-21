#!/bin/sh
# Uso exclusivo do mantenedor, a partir da raiz do repositório.
set -eu
hub=${1:?Informe o usuário do Docker Hub}
case "$hub" in *[!a-z0-9_-]*) echo "Usuário inválido" >&2; exit 1;; esac
for component in backend frontend; do
  local_image="guess-game-$component:2.0.0"
  docker image inspect "$local_image" >/dev/null
  docker tag "$local_image" "$hub/$local_image"
  docker push "$hub/$local_image"
done
docker buildx imagetools create -t "$hub/guess-game-postgres:16.16-bookworm" postgres:16.16-bookworm
for name in guess-game-backend:2.0.0 guess-game-frontend:2.0.0 guess-game-postgres:16.16-bookworm; do
  manifest=$(docker buildx imagetools inspect "$hub/$name")
  for platform in linux/amd64 linux/arm64; do
    echo "$manifest" | grep -F "$platform"
  done
done
values=k8s/guess-game/values.yaml
sed -e "s|^dockerHub:.*|dockerHub: $hub|" \
    -e "s|^  image: .*|  image: $hub/guess-game-postgres:16.16-bookworm|" "$values" > "$values.tmp"
mv "$values.tmp" "$values"
helm lint k8s/guess-game
