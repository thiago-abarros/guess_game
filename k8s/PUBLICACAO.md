# Publicação pelo mantenedor

O avaliador usa apenas o README. A publicação requer acesso de escrita aos repositórios públicos `guess-game-backend`, `guess-game-frontend` e `guess-game-postgres` no Docker Hub do aluno.

Na máquina de desenvolvimento com Docker Desktop e armazenamento de imagens containerd, as duas imagens 2.0.0 já estão preparadas. Para reproduzir a compilação em outra máquina com suporte a AMD64 e ARM64, use na raiz do projeto:

```sh
docker buildx build --platform linux/amd64,linux/arm64 --target runtime -f docker/backend/Dockerfile -t guess-game-backend:2.0.0 --load .
docker buildx build --platform linux/amd64,linux/arm64 -t guess-game-frontend:2.0.0 --load frontend
```

Entre com a conta do aluno e publique as imagens locais. Substitua USUARIO pelo nome da conta.

```sh
docker login
sh k8s/publicar.sh USUARIO
```

O script envia as duas imagens, copia o índice da imagem oficial do Postgres 16.16 e confere as arquiteturas. Em seguida atualiza o arquivo de valores do chart. Confirme em um cluster novo, sem imagens importadas ou credenciais, que o procedimento do README funciona. Versione o arquivo de valores atualizado junto com a retirada do aviso de publicação pendente.
