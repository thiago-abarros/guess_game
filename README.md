# Guess Game com Docker Compose

**URL do jogo após `docker compose up` — [http://localhost:3000](http://localhost:3000).**

O NGINX serve o React e distribui as chamadas da API entre duas réplicas Flask. Ambas usam o mesmo Postgres. Uma partida criada por uma réplica pode ser resolvida pela outra. Os fontes Python e React, o lockfile do frontend e os testes vêm do [demo original no commit 2c15943](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1).

## Instalar e rodar

1. Instale o Docker Desktop em modo de containers Linux ou o Docker Engine com o plugin Compose v2 no Linux. Inicie o Docker e confirme que `docker version` mostra o servidor e que `docker compose version` responde. [Instalação do Compose](https://docs.docker.com/compose/install/)
2. Clone a **branch da atividade** e entre na pasta do projeto. A branch padrão `main` contém o demo original. O primeiro build precisa de acesso aos registros de imagens, ao npm e ao PyPI.

   ```sh
   git clone --branch atividade-docker-compose https://github.com/thiago-abarros/guess_game.git
   cd guess_game
   ```
3. Suba os serviços. Os valores padrão já permitem jogar, inclusive sem arquivo `.env`.

   ```sh
   docker compose up -d --build --wait
   docker compose ps
   ```

4. Abra o jogo no navegador do host. Em **Create a Game**, informe uma palavra e guarde o **Game ID**. Em **Breaker**, insira esse ID e a mesma palavra para receber **Result: Correct**. As duas telas também aceitam acesso direto. [Criar partida](http://localhost:3000/maker) · [Dar um palpite](http://localhost:3000/breaker)

O comando simples `docker compose up` também inicia o jogo e acompanha os logs no terminal. A primeira execução pode informar que as imagens locais da aplicação ainda não existem no registro e prosseguir com o build. Para mudar a porta, copie `.env.example` para `.env`, ajuste `HTTP_PORT` e execute `docker compose up -d --wait`. A porta publicada fica restrita ao host.

## Desenvolver no Dev Container

Instale o VS Code e a extensão **Dev Containers**. Com o Docker iniciado, abra a pasta do projeto e execute **Dev Containers: Reopen in Container** na paleta de comandos. No Windows, use o Docker Desktop com containers Linux, preferencialmente abrindo a pasta pelo WSL 2. [Guia do VS Code](https://code.visualstudio.com/docs/devcontainers/tutorial)

No terminal integrado, execute estes comandos na raiz do projeto.

```sh
make setup
make status
make check
```

O ambiente inclui Python 3.12.16, Node 18.20.8, npm, Git, GNU Make e o cliente Docker com Compose. O socket `/var/run/docker.sock` dá ao Dev Container acesso ao daemon do host. Por isso, o terminal e o host administram os mesmos serviços e o navegador do host abre a URL da porta 3000. Para alterações no próprio ambiente de desenvolvimento, use **Dev Containers: Rebuild Container**.

`make setup` copia `.env.example` apenas quando `.env` ainda não existe, valida o Compose, constrói as imagens e aguarda os quatro containers ficarem saudáveis. Repita esse comando após alterar um Dockerfile ou a configuração do NGINX. No dia a dia, use `make down` para encerrar preservando o volume e `make up` para voltar a jogar. `make check` consulta o Flask pelo NGINX e deve retornar `{"status":"ok"}`. Para consultar os logs, use `make logs`. O resumo dos comandos está em `make help`. Esses atalhos também funcionam em um terminal do host com GNU Make.

## Estrutura e decisões de design

| Componente | Arquivos | Decisão |
| --- | --- | --- |
| Orquestração | `docker-compose.yml` | Três serviços e quatro containers por padrão. Os testes de saúde ordenam a subida do banco, da API e do proxy. |
| Backend | `docker/backend/Dockerfile`, `constraints.txt` e `gunicorn.conf.py` na mesma pasta | Python 3.12 e Gunicorn carregam a aplicação Flask original. As dependências Python têm versões fixadas. Cada réplica tem um worker síncrono, pois o demo guarda uma conexão Postgres por processo. Um bloqueio no Postgres durante o carregamento do worker permite que uma réplica por vez inicialize a tabela do demo. O Gunicorn verifica a conexão antes da rota e a reabre se o banco tiver reiniciado. |
| Frontend e proxy | `frontend/Dockerfile` e `frontend/default.conf` | Node 18 compila o React com `npm ci` e o lockfile original. A imagem final contém NGINX 1.28.3 e os arquivos estáticos. O fallback para `index.html` atende as rotas do React. |
| API e balanceamento | `frontend/default.conf` | No build, `REACT_APP_BACKEND_URL=/api`. O NGINX remove esse prefixo e encaminha ao serviço `backend:5000` em round-robin. O DNS interno do Docker e o parâmetro `resolve` atualizam os endereços ao recriar ou escalar réplicas. [Upstreams do NGINX](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) |
| Banco e volume | Serviço `db` e volume `pgdata` | Postgres 16.16 armazena as partidas em `/var/lib/postgresql/data`. O volume nomeado sobrevive à recriação do container e a `docker compose down`. |
| Redes | `web` e `data` | NGINX e Flask compartilham `web`. Flask e Postgres compartilham a rede interna `data`. Apenas o NGINX publica porta no host. |
| Recuperação | `restart: unless-stopped` nos três serviços | O Docker reinicia um processo que cai. Uma parada manual é respeitada. O estado `unhealthy` ajuda no diagnóstico e na ordem de partida. A política de reinício atua quando o processo termina. |
| Desenvolvimento | `.devcontainer/` | Padroniza as ferramentas e permite construir a entrega no mesmo daemon Docker usado para avaliá-la. |

O Compose fornece as variáveis `FLASK_DB_*` ao processo, incluindo `FLASK_DB_HOST=db`. O script `start-backend.sh` do demo define o host como `localhost` e serve apenas à execução original. A senha padrão destina-se à atividade local. O demo escreve sua configuração no log de inicialização. Revise esse log antes de compartilhá-lo.

## Conferir os critérios de avaliação

**Simular uma partida.** Com os serviços em execução, rode `make play` na raiz do projeto. O script envia ao NGINX as mesmas chamadas de API das telas Maker e Breaker. Ele cria uma partida com a palavra `vento`, mostra o ID, tenta `lento` para obter uma dica e tenta `vento` para confirmar o resultado `Correct`. Cada execução grava uma nova partida no Postgres. Você também pode usar o ID exibido para jogar pelo navegador. [Abrir o Breaker](http://localhost:3000/breaker)

**Comunicação e balanceamento.** Execute na raiz do projeto, pelo host ou pelo Dev Container:

```sh
docker compose ps
docker compose exec -T frontend sh -c 'for i in 1 2 3 4 5 6; do wget -qO- http://127.0.0.1/api/health; done'
docker compose logs --tail=30 frontend
```

Espere quatro containers saudáveis, seis respostas `{"status":"ok"}` e dois endereços distintos de `upstream=...:5000` nas linhas de `/api/health`. Os IPs dependem da rede local. Para testar com três réplicas, rode `docker compose up -d --wait --scale backend=3`. Para voltar a duas, repita com `--scale backend=2`.

**Recuperação de uma réplica.** Com o jogo em execução, encerre o processo da primeira réplica a partir do próprio container:

```sh
docker compose exec -T --index 1 backend sh -c 'kill -TERM 1'
docker compose ps
docker compose ps -q backend | xargs docker inspect --format '{{.Name}} {{.RestartCount}} {{.State.Health.Status}}'
```

Após alguns segundos, o contador deve aumentar e a réplica deve voltar a `healthy`. Use o ID de uma partida existente para conferir o resultado pelo navegador.

**Persistência.** Crie uma partida, anote seu ID e execute:

```sh
docker compose down
docker compose up -d --wait
```

Use o mesmo ID e a mesma palavra em **Breaker**. O resultado esperado é **Correct**. A opção `down -v` apaga o volume e as partidas. Para apenas encerrar a atividade e preservar os dados, use `docker compose down`.

## Atualizar um componente

As referências completas das imagens ficam em `.env.example`. Copie esse arquivo para `.env` e altere apenas a variável do componente desejado. As tags iniciais do backend e do frontend são produzidas localmente. Para consumir uma versão publicada, use o nome completo do seu registro com a tag ou o digest.

| Variável | Serviço | Conteúdo atualizado |
| --- | --- | --- |
| `BACKEND_IMAGE` | `backend` | Flask, dependências Python e servidor Gunicorn |
| `FRONTEND_IMAGE` | `frontend` | Build React e configuração do NGINX |
| `POSTGRES_IMAGE` | `db` | Binários do Postgres compatíveis com o volume |

Para instalar um backend **já publicado**, ajuste `BACKEND_IMAGE` e execute:

```sh
docker compose pull backend
docker compose up -d --no-build --no-deps --wait backend
```

Use os mesmos dois comandos com `frontend` para uma nova versão do frontend e do proxy. Para testar uma nova versão **construída localmente**, defina uma nova tag, por exemplo `BACKEND_IMAGE=guess-game-backend:1.0.2`, e execute `docker compose build backend` seguido do comando `up` acima. Para retornar a uma imagem anterior, restaure a referência e reaplique o serviço.

Para atualizar o Postgres **dentro da série 16**, faça um backup fora do volume, ajuste `POSTGRES_IMAGE` para a versão pretendida e execute na raiz:

```sh
docker compose exec -T db pg_dump -U guess -d guess -Fc > guess-backup.dump
docker compose pull db
docker compose up -d --no-build --wait
```

O Compose reutiliza `pgdata`. Para trocar a versão principal, por exemplo de 16 para 17, planeje a migração com `pg_upgrade` ou restaure o backup em um volume novo. A troca de tag sozinha atende às atualizações compatíveis com o formato dos dados. [Atualizações do PostgreSQL](https://www.postgresql.org/docs/16/upgrading.html)

## Entrega no GitHub

A branch `atividade-docker-compose` reúne os arquivos da atividade. A comparação com a `main` mostra todas as mudanças desde o demo. [Comparar a entrega com o original](https://github.com/thiago-abarros/guess_game/compare/main...atividade-docker-compose)

Use `git ls-files 'Makefile' '*Dockerfile' 'docker-compose.yml' '.devcontainer/*' '.env.example'` para conferir os arquivos de entrega. O `.gitignore` exclui o `.env` local, backups do banco, dependências, caches e arquivos da IDE.
