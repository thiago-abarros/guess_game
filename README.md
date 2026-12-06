# Guess Game com Docker Compose

**Abra o jogo no navegador do host.** Com a porta padrão, os endereços são [Início](http://localhost:3000/), [Criar partida](http://localhost:3000/maker), [Dar um palpite](http://localhost:3000/breaker) e [Saúde da API](http://localhost:3000/api/health).

O NGINX serve o React e distribui as chamadas da API entre duas réplicas Flask. Ambas usam o mesmo Postgres. Uma partida criada por uma réplica pode ser resolvida pela outra. Os fontes Python e React, o lockfile do frontend e os testes vêm do [demo original no commit 2c15943](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1).

## Instalar e rodar

1. Instale o Docker Desktop em modo de containers Linux ou o Docker Engine com o plugin Compose v2 no Linux. Inicie o Docker e confirme que `docker version` mostra o servidor e que `docker compose version` responde. [Instalação do Compose](https://docs.docker.com/compose/install/)
2. Clone a **branch da atividade** e entre na pasta do projeto. A branch padrão `main` contém o demo original. O primeiro build precisa de acesso aos registros de imagens, ao npm e ao PyPI.

   ```sh
   git clone --branch atividade-docker-compose https://github.com/thiago-abarros/guess_game.git
   cd guess_game
   ```
3. Na raiz do repositório, suba os serviços em primeiro plano. Os valores padrão já permitem jogar, inclusive sem arquivo `.env`. O NGINX imprime os endereços ao iniciar, incluindo as duas rotas de API que recebem requisições POST.

   ```sh
   docker compose up
   ```

4. Abra o jogo no navegador do host. Em **Create a Game**, informe uma palavra e guarde o **Game ID**. Em **Breaker**, insira esse ID e a mesma palavra para receber **Result: Correct**. As duas telas também aceitam acesso direto. [Criar partida](http://localhost:3000/maker) · [Dar um palpite](http://localhost:3000/breaker)

Para jogar pela API, envie JSON para `POST /api/create`, por exemplo `{"password":"vento"}`. Use o `game_id` retornado na URL de `POST /api/guess/{game_id}` e envie `{"guess":"vento"}`.

Para iniciar em segundo plano, use `make setup` na primeira execução e `make up` nas seguintes. Ambos aguardam a prontidão e imprimem as URLs, inclusive quando os containers já estão em execução. Use `make urls` para consultá-las a qualquer momento. Em um host com apenas Docker, use a sequência equivalente. A opção `-d` envia a saída do NGINX para os logs, e o segundo comando exibe os endereços no terminal.

```sh
docker compose up -d --build --wait
docker compose exec -T frontend /docker-entrypoint.d/40-show-urls.sh
```

Para mudar a porta, ajuste `HTTP_PORT` no `.env` (por exemplo, `8088`) e reaplique com `make up`. Se precisar criar o arquivo, copie `.env.example` para `.env`. O endereço inicial passa a ser `http://localhost:8088/`. Apenas o NGINX publica uma porta no host, restrita a loopback.

Se um `.env` anterior ainda aponta para `guess-game-frontend:1.0.0`, atualize `FRONTEND_IMAGE` para `guess-game-frontend:1.0.1` e rode `make setup` para incluir o anúncio de URLs na imagem do NGINX.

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

### Testes da aplicação

Execute os testes na raiz do repositório, pelo host ou pelo Dev Container. O Makefile constrói runners de teste em containers, e o E2E inicia o jogo antes de abrir o Cypress. A primeira execução baixa a imagem do navegador e instala as dependências.

```sh
make test-backend   # pytest, testes da aplicação Flask
make test-frontend  # Jest, testes dos componentes React
make test-e2e       # Cypress, fluxos completos pelo NGINX e Postgres
make test-infra     # balanceamento e recuperação automática em containers isolados
make test           # todos os comandos acima
```

Os testes de backend e frontend usam imagens com Python 3.12 e Node 18 e dispensam o banco. O Cypress usa a imagem oficial `cypress/included:13.16.0` na rede `app`, com `CYPRESS_BASE_URL=http://frontend`. Os testes E2E criam partidas no volume Postgres da instalação em execução. Os runners pertencem ao perfil `tests` e não são iniciados por `docker compose up`.

O `make test-infra` usa Python 3 no terminal do host ou do Dev Container. Ele cria um projeto Compose próprio com porta HTTP dinâmica e volume separado, faz oito chamadas ao NGINX, confirma dois endereços de backend nos logs, encerra os processos principais dos containers e aguarda o contador de reinícios aumentar e a saúde voltar a `healthy`. Para o Postgres, usa `pg_ctl` em modo imediato para simular uma falha abrupta. Depois de cada falha, ele executa uma partida completa pelo proxy. Ao terminar, remove os containers, as redes, o volume e as imagens gerados para esse teste. Uma falha em qualquer verificação encerra o comando com código diferente de zero.

A saída mostra, para cada uma das oito requisições, o nome e o endereço `IP:5000` da réplica escolhida pelo NGINX e a contagem final por container. Antes de interromper backend, banco ou frontend, o script anuncia a ação e mostra o contador de reinícios anterior. Após cada interrupção, informa o novo contador, o estado `healthy` e confirma que o ID de uma partida anterior continua válido. Os emojis marcam as etapas de início, balanceamento, falha, recuperação e limpeza. Os IPs variam conforme a rede criada pelo Docker.

## Estrutura e decisões de design

| Componente | Arquivos | Decisão |
| --- | --- | --- |
| Orquestração | `docker-compose.yml` | Três serviços e quatro containers por padrão. Os testes de saúde ordenam a subida do banco, da API e do proxy. |
| Backend | `docker/backend/Dockerfile`, `constraints.txt` e `gunicorn.conf.py` na mesma pasta | Python 3.12 e Gunicorn carregam a aplicação Flask original. As dependências Python têm versões fixadas. Cada réplica tem um worker síncrono, pois o demo guarda uma conexão Postgres por processo. Um bloqueio no Postgres durante o carregamento do worker permite que uma réplica por vez inicialize a tabela do demo. O Gunicorn verifica a conexão antes da rota e a reabre se o banco tiver reiniciado. |
| Frontend e proxy | `frontend/Dockerfile` e `frontend/default.conf` | Node 18 compila o React com `npm ci` e o lockfile original. A imagem final contém NGINX 1.28.3 e os arquivos estáticos. O fallback para `index.html` atende as rotas do React. |
| API e balanceamento | `frontend/default.conf` | No build, `REACT_APP_BACKEND_URL=/api`. O NGINX remove esse prefixo e encaminha ao serviço `backend:5000` em round-robin. O DNS interno do Docker e o parâmetro `resolve` atualizam os endereços ao recriar ou escalar réplicas. [Upstreams do NGINX](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) |
| Banco e volume | Serviço `db` e volume `pgdata` | Postgres 16.16 armazena as partidas em `/var/lib/postgresql/data`. O volume nomeado sobrevive à recriação do container e a `docker compose down`. |
| Redes | `edge`, `app` e `data` | O NGINX participa de `edge` e `app`, o Flask de `app` e `data`, e o Postgres apenas de `data`. As redes `app` e `data` são internas. Apenas o NGINX publica uma porta no host. |
| Recuperação | `restart: unless-stopped` nos três serviços | O Docker reinicia um processo que cai. Uma parada manual é respeitada. O estado `unhealthy` ajuda no diagnóstico e na ordem de partida. A política de reinício atua quando o processo termina. |
| Desenvolvimento | `.devcontainer/` | Padroniza as ferramentas e permite construir a entrega no mesmo daemon Docker usado para avaliá-la. |

O Compose fornece as variáveis `FLASK_DB_*` ao processo, incluindo `FLASK_DB_HOST=db`. O script `start-backend.sh` do demo define o host como `localhost` e serve apenas à execução original. A senha padrão destina-se à atividade local. O demo escreve sua configuração no log de inicialização. Revise esse log antes de compartilhá-lo.

### Segmentação de rede

| Origem | Destino permitido | Motivo |
| --- | --- | --- |
| Navegador no host | NGINX em `127.0.0.1:3000` | Porta HTTP publicada pelo serviço `frontend`, com porta ajustável por `HTTP_PORT`. |
| NGINX | Réplicas Flask em `backend:5000` | Ambos participam da rede interna `app`. |
| Flask | Postgres em `db:5432` | Ambos participam da rede interna `data`. |

O NGINX participa de `edge` e `app`, e o Postgres participa apenas de `data`. A rede `edge` permite que o proxy receba o tráfego publicado no host. Esse isolamento por participação em redes simula grupos de acesso entre camadas. Em uma implantação em nuvem, regras de firewall ou grupos de segurança do provedor controlariam também o tráfego externo à máquina Docker. A publicação em `127.0.0.1` torna o jogo acessível pelo navegador do próprio host. Para acesso de outros computadores, seria necessário configurar a interface de publicação e as regras de entrada do ambiente.

Confira a topologia em execução com `docker compose ps` e `docker network inspect guess-game_app guess-game_data guess-game_edge`. O nome `guess-game` vem da chave `name` do Compose. `make play` exercita o caminho NGINX → Flask → Postgres e confirma que a partida pode ser lida pelas réplicas.

Se você já iniciou esta branch antes da criação das três redes, recrie uma vez o container do banco para atualizar seu registro no DNS do Compose. O volume `pgdata` continua associado ao serviço e conserva as partidas.

```sh
docker compose up -d --force-recreate --no-deps --wait db
make up
```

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

O Compose lê a imagem de cada serviço no `.env`. O `make setup` cria esse arquivo na primeira execução. Para atualizar, edite a referência do componente escolhido e mantenha o mesmo projeto Compose para reutilizar o volume `pgdata`.

| Variável no `.env` | Serviço | O que a imagem contém |
| --- | --- | --- |
| `BACKEND_IMAGE` | `backend` | Flask, dependências Python e Gunicorn |
| `FRONTEND_IMAGE` | `frontend` | React compilado, NGINX e sua configuração |
| `POSTGRES_IMAGE` | `db` | Servidor Postgres |

**Backend ou frontend já publicado.** Informe o nome completo da imagem no registro com a tag ou o digest. Execute o par de comandos do componente escolhido, com o restante do jogo em execução.

```sh
# Atualizar as duas réplicas Flask
docker compose pull backend
docker compose up -d --no-build --no-deps --wait backend
```

```sh
# Atualizar o React e o NGINX
docker compose pull frontend
docker compose up -d --no-build --no-deps --wait frontend
```

**Imagem construída localmente.** As tags padrão do backend e frontend são produzidas pelos Dockerfiles do projeto. Para criar outra versão, defina uma nova tag no `.env`, por exemplo `FRONTEND_IMAGE=guess-game-frontend:1.0.2`. Execute `docker compose build frontend` e depois o comando `up` do frontend acima. O mesmo procedimento vale para `backend`. Para voltar à versão anterior da aplicação, restaure a referência no `.env` e reaplique o serviço.

**Postgres.** Para atualizar dentro da série 16, primeiro faça um backup com o banco atual. O comando abaixo salva o arquivo na pasta do projeto.

```sh
docker compose exec -T db pg_dump -U guess -d guess -Fc > guess-backup.dump
```

Ajuste `POSTGRES_IMAGE` para a nova versão compatível e aplique ao banco. A API pode ficar temporariamente indisponível durante a troca. O volume conserva as partidas e o Gunicorn reabre as conexões quando o Postgres volta.

```sh
docker compose pull db
docker compose up -d --no-build --no-deps --wait db
```

Uma mudança de versão principal, como de 16 para 17, exige migração com `pg_upgrade` ou restauração do backup em um volume novo. [Atualizações do PostgreSQL](https://www.postgresql.org/docs/16/upgrading.html)

**Conferir a atualização.** Use `docker compose images` para conferir a imagem em uso, `make urls` para consultar os endereços e `make play` para verificar uma partida pelo NGINX. Após atualizar o banco, você também pode conferir uma partida existente usando seu ID em **Breaker**.

## Entrega no GitHub

A branch `atividade-docker-compose` reúne os arquivos da atividade. A comparação com a `main` mostra todas as mudanças desde o demo. [Comparar a entrega com o original](https://github.com/thiago-abarros/guess_game/compare/main...atividade-docker-compose)

Use `git ls-files 'Makefile' '*Dockerfile' 'docker-compose.yml' '.devcontainer/*' '.env.example'` para conferir os arquivos de entrega. O `.gitignore` exclui o `.env` local, backups do banco, dependências, caches e arquivos da IDE.

### Capturas para a apresentação

As [evidências visuais](evidencias/README.md) mostram a página inicial, a criação e a conclusão de uma partida, os quatro containers saudáveis, as URLs disponíveis, a distribuição de oito requisições entre as duas réplicas e a recuperação após falhas simuladas. Os arquivos `.log` preservam as saídas completas dos comandos. Os quadros de infraestrutura foram renderizados a partir desses logs para facilitar a leitura dos prints.
