# Guess Game · Docker Compose e Kubernetes

No Guess Game, uma pessoa escolhe uma palavra e compartilha o **Game ID**. Outra usa esse código para enviar palpites e receber dicas até acertar. O desafio de infraestrutura é fazer com que a partida continue disponível mesmo quando o próximo palpite chega a outra instância da API.

As duas atividades usam o [mesmo jogo de referência](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1), preservando os fontes do React e do Flask. A Unidade I executa os serviços com Docker Compose. A Unidade II leva a arquitetura para o Kubernetes e ajusta a quantidade de réplicas conforme a carga.

## Escolha a entrega

| Atividade | Branch da entrega | Arquivos principais |
| --- | --- | --- |
| **Unidade I** | [Docker Compose](https://github.com/thiago-abarros/guess_game/tree/atividade-docker-compose) | [docker-compose.yml](https://github.com/thiago-abarros/guess_game/blob/atividade-docker-compose/docker-compose.yml) · [NGINX](https://github.com/thiago-abarros/guess_game/blob/atividade-docker-compose/frontend/default.conf) |
| **Unidade II** | [Kubernetes no K3D com Helm](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm) | [Chart Helm](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm/k8s/guess-game) · [Diagrama](https://github.com/thiago-abarros/guess_game/blob/feature/k3d-helm/k8s/arquitetura.svg) · [Evidências](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm/k8s/evidencias) |

A `main` contém os arquivos do Compose. Os roteiros abaixo baixam as branches de entrega em pastas separadas. Mantenha esta página aberta para consultar os comandos e o [guia de testes](docs/testes.md). **Escolha uma unidade e siga apenas o roteiro correspondente.** Ambas usam [http://localhost:3000](http://localhost:3000/) por padrão e mantêm bancos independentes.

[Unidade I · Compose](#unidade-i-com-docker-compose) · [Unidade II · K3D](#unidade-ii-com-k3d-e-helm) · [URLs e teste rápido](#urls-e-teste-rápido) · [Comandos](#comandos-de-operação) · [Casos de teste](docs/testes.md) · [Arquitetura](#como-uma-partida-percorre-o-sistema)

## Antes de começar

Use um terminal Linux, macOS ou WSL 2 com Git, curl, acesso à internet e [Docker](https://docs.docker.com/engine/install/) em execução no modo de containers Linux. Na Unidade II, você também pode usar a [máquina virtual do curso](https://storage.googleapis.com/iec-containers-orquestration/iec-containers.zip). Execute os comandos dentro da VM se o Docker estiver nela.

```sh
git --version
curl --version
docker version
```

No Docker Desktop, inicie o aplicativo e use containers Linux. No Linux com Docker Engine e systemd, use `sudo systemctl start docker` se o daemon estiver parado. O comando `docker version` deve mostrar o cliente e o servidor. Se faltar a seção `Server`, confira o acesso do usuário ao daemon. O React é compilado com Node 18 e a API usa Python 3.12. Você não precisa instalar Node ou Python no host para jogar.

## Unidade I com Docker Compose

Use o [Docker Compose v2](https://docs.docker.com/compose/install/) com suporte a `--wait`. O primeiro build acessa Docker Hub, npm e PyPI. Os valores padrão dispensam a criação de um arquivo `.env`. Comece em uma pasta onde ainda não exista `guess-compose`. Se já estiver na raiz da branch `atividade-docker-compose` ou da `main`, pule o clone e o `cd`.

```sh
docker compose version
git clone --branch atividade-docker-compose --single-branch https://github.com/thiago-abarros/guess_game.git guess-compose
cd guess-compose
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS http://localhost:3000/api/health
```

Espere **quatro containers saudáveis** (NGINX, dois backends e PostgreSQL) e `{"status":"ok"}`. Abra [o jogo](http://localhost:3000/) e faça o [teste rápido](#urls-e-teste-rápido). O [parâmetro `-d`](https://docs.docker.com/reference/cli/docker/compose/up/) mantém os serviços em segundo plano.

Para retomar em `guess-compose`, use `docker compose up -d --wait`. Se a porta 3000 estiver ocupada, use `HTTP_PORT=8088 docker compose up -d --build --wait` e acesse [localhost:8088](http://localhost:8088/). Para manter a porta nas próximas execuções, defina `HTTP_PORT=8088` no `.env`.

## Unidade II com K3D e Helm

O chart usa as imagens públicas [frontend 2.0.0](https://hub.docker.com/r/withouttabs/guess-game-frontend/tags), [backend 2.0.0](https://hub.docker.com/r/withouttabs/guess-game-backend/tags) e [PostgreSQL 16.16](https://hub.docker.com/r/withouttabs/guess-game-postgres/tags). **Não é preciso fazer login no Docker Hub, compilar imagens ou iniciar o Compose.**

### Verificar as ferramentas

Na OVA, use o K3D fornecido pelo curso. Confira as ferramentas abaixo. Se algum comando não existir, abra a seção de instalação correspondente e repita a verificação antes de prosseguir. O ambiente de validação usou K3D 5.8.3, K3s 1.31.5 e Helm 3.19.0.

```sh
k3d version
kubectl version --client
helm version --short
k3d cluster list
```

<details>
<summary>Instalar K3D e kubectl ausentes no Linux</summary>

Com o Docker ativo, use este bloco para instalar apenas os comandos ausentes em Linux AMD64 ou ARM64. Ele verifica os arquivos de [K3D 5.8.3](https://k3d.io/v5.8.3/) e [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) com SHA-256. Para outro terminal, repita `export PATH="$HOME/.local/guess/bin:$PATH"`.

```sh
sh -eu <<'INSTALL_CLI'
case "$(uname -m)" in
  x86_64|amd64) arch=amd64 ;;
  aarch64|arm64) arch=arm64 ;;
  *) echo "Arquitetura não prevista neste guia" >&2; exit 1 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
bin="$HOME/.local/guess/bin"
if ! command -v k3d >/dev/null; then
  url=https://github.com/k3d-io/k3d/releases/download/v5.8.3
  curl -fsSL "$url/k3d-linux-$arch" -o k3d
  curl -fsSL "$url/checksums.txt" -o checksums.txt
  awk -v alvo="_dist/k3d-linux-$arch" '$2==alvo {print $1 "  k3d"}' checksums.txt | sha256sum -c -
  install -Dm755 k3d "$bin/k3d"
fi
if ! command -v kubectl >/dev/null; then
  url="https://dl.k8s.io/release/v1.31.5/bin/linux/$arch/kubectl"
  curl -fsSL "$url" -o kubectl
  curl -fsSL "$url.sha256" -o kubectl.sha256
  echo "$(cat kubectl.sha256)  kubectl" | sha256sum -c -
  install -Dm755 kubectl "$bin/kubectl"
fi
INSTALL_CLI
export PATH="$HOME/.local/guess/bin:$PATH"
k3d version
kubectl version --client
```

</details>

<details>
<summary>Instalar o Helm 3 no Linux se estiver ausente</summary>

O bloco instala o [binário oficial do Helm](https://helm.sh/docs/v3/intro/install/) para AMD64 ou ARM64 sem `sudo`. Requer curl, tar, gzip e GNU coreutils. A verificação deve mostrar `OK` e a versão final deve começar com `v3.19.0`.

```sh
sh -eu <<'INSTALL_HELM'
case "$(uname -m)" in
  x86_64|amd64) arch=amd64 ;;
  aarch64|arm64) arch=arm64 ;;
  *) echo "Arquitetura não prevista neste guia" >&2; exit 1 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
pacote="helm-v3.19.0-linux-$arch.tar.gz"
curl -fsSLO "https://get.helm.sh/$pacote"
curl -fsSLO "https://get.helm.sh/$pacote.sha256sum"
sha256sum -c "$pacote.sha256sum"
tar -xzf "$pacote" "linux-$arch/helm"
install -Dm755 "linux-$arch/helm" "$HOME/.local/helm3/bin/helm"
INSTALL_HELM
export PATH="$HOME/.local/helm3/bin:$PATH" && helm version --short
```

Em outro terminal, repita `export PATH="$HOME/.local/helm3/bin:$PATH"` para usar essa instalação.

</details>

### Instalar e abrir o jogo

Comece em uma pasta onde ainda não exista `guess-k3d`. Se já estiver na raiz de `feature/k3d-helm`, pule o clone e o `cd`. A sequência cria um cluster dedicado chamado `guess-lab`. **Se ele já existir e estiver ativo**, pule a linha `k3d cluster create guess-lab`. Se estiver parado, use `k3d cluster start guess-lab` no lugar da criação. Para usar outro cluster K3D ativo da OVA, pule a criação e selecione o contexto dele com `kubectl config use-context k3d-NOME`, trocando `NOME` pelo nome listado.

```sh
git clone --branch feature/k3d-helm --single-branch https://github.com/thiago-abarros/guess_game.git guess-k3d
cd guess-k3d
k3d cluster create guess-lab
kubectl config use-context k3d-guess-lab
kubectl get nodes
kubectl get storageclass local-path
kubectl -n kube-system rollout status deployment/metrics-server --timeout=3m
helm upgrade --install game ./k8s/guess-game -n guess --create-namespace --wait --timeout 10m
kubectl -n guess get pods,svc,pvc,hpa
helm test game -n guess --logs
kubectl -n guess port-forward svc/frontend 3000:80
```

A instalação deve mostrar `STATUS: deployed`, PVC `Bound` e `Phase: Succeeded` no teste. O HPA pode exibir `<unknown>` até o Metrics Server coletar as primeiras amostras.

**Mantenha o port-forward aberto** e use [localhost:3000](http://localhost:3000/). Para rodar as duas unidades ao mesmo tempo, mantenha o Compose em 3000 e substitua apenas o último comando do K3D por `kubectl -n guess port-forward svc/frontend 8080:80`. Abra [localhost:8080](http://localhost:8080/). Se o pod do frontend for substituído, repita o port-forward.

## Acessar a VM pelo navegador do host

Se o navegador estiver na própria VM, use as URLs locais. Para usar o navegador do host com SSH disponível na VM, mantenha os serviços ativos e abra outro terminal **no host**. Substitua `USUARIO` e `IP_DA_VM` pelos dados da VM.

```sh
ssh -N -L 3000:127.0.0.1:3000 USUARIO@IP_DA_VM
```

Mantenha a conexão aberta. A primeira porta é a do host e a última é a da VM. Por exemplo, se o host já usa 3000 e a VM atende em 3000, use `8080:127.0.0.1:3000` e abra [localhost:8080](http://localhost:8080/).

## URLs e teste rápido

Os links usam a porta padrão. Se escolheu outra, troque apenas o número da porta.

| Objetivo | URL | Resultado esperado |
| --- | --- | --- |
| Abrir o jogo | [Início](http://localhost:3000/) | Navegação para Maker e Breaker |
| Criar uma partida | [Maker](http://localhost:3000/maker) | Digite `vento`, clique em **Create Game** e copie o Game ID |
| Testar um erro | [Breaker](http://localhost:3000/breaker) | Use o ID e `lento` para receber uma dica |
| Acertar | [Breaker](http://localhost:3000/breaker) | Com o mesmo ID, envie `vento` e confira `Result: Correct` |
| Consultar a API | [Saúde](http://localhost:3000/api/health) | `{"status":"ok"}` |

Para verificar pelo terminal, mantenha o frontend acessível e execute em uma segunda janela.

```sh
curl -fsS http://localhost:3000/api/health
```

## Comandos de operação

Execute os comandos do Compose em `guess-compose` e os do Helm em `guess-k3d`. Para o Kubernetes, confirme o contexto com `kubectl config current-context`.

| Ação | Unidade I | Unidade II |
| --- | --- | --- |
| Verificar estado | `docker compose ps` | `kubectl -n guess get pods,svc,pvc,hpa` |
| Consultar o proxy | `docker compose logs --tail=50 frontend` | `kubectl -n guess logs deploy/frontend --tail=50` |
| Testar o jogo | `make play` com GNU Make | `helm test game -n guess --logs` |
| Atualizar | `docker compose up -d --build --wait` | `helm upgrade game ./k8s/guess-game -n guess --wait --timeout 10m` |
| Encerrar preservando partidas | `docker compose down` | Ctrl+C encerra o acesso. `helm uninstall game -n guess` remove a aplicação e mantém o PVC e o Secret |
| Retomar | `docker compose up -d --wait` | Repita a instalação no mesmo namespace e o port-forward |

Para atualizar versões, veja o [procedimento do Compose](https://github.com/thiago-abarros/guess_game/tree/atividade-docker-compose#atualizar-um-componente) para imagens locais ou publicadas. No Helm, altere `frontend.tag`, `backend.tag` ou `postgres.image` em `k8s/guess-game/values.yaml` e execute o comando de atualização da tabela. Use tags já publicadas e mantenha o PostgreSQL na série 16 até planejar uma migração. Faça backup antes de atualizar o banco. **Excluir volumes, o namespace ou o cluster pode apagar as partidas.**

Se algo falhar, confira o primeiro comando com erro. Para uma falha de inicialização no Compose, consulte `docker compose logs --tail=80`. No K3D, use `kubectl -n guess get events --sort-by=.lastTimestamp`. Para `ImagePullBackOff`, verifique a conexão com o Docker Hub. Para PVC pendente, confira `kubectl get storageclass local-path`. Se a CPU permanecer desconhecida, confira `kubectl top nodes` e `kubectl -n kube-system logs deploy/metrics-server`.

Para remover um cluster descartável criado por este guia, use `k3d cluster delete guess-lab` somente quando puder descartar os dados. Preserve os clusters fornecidos pelo curso.

O [guia de testes](docs/testes.md) detalha os casos de API, falhas e recuperação, distribuição de chamadas e autoescala.

## Como uma partida percorre o sistema

```mermaid
flowchart LR
    browser["React no navegador"] -->|"localhost:3000"| nginx["NGINX"]
    nginx -->|"HTML, CSS e JavaScript"| browser
    nginx -->|"/api/*"| api["Réplicas Flask e Gunicorn"]
    api -->|"Criar ou consultar partida"| db[("PostgreSQL")]
    db --> storage["Volume persistente"]
```

1. **Abrir o jogo.** O NGINX entrega os arquivos do React ao navegador. O frontend usa a mesma origem para chamar a API. Apenas a porta do frontend precisa estar acessível no host.
2. **Criar a partida.** Em *Maker*, o navegador envia a palavra para `POST /api/create`. O NGINX remove o prefixo `/api` e encaminha a requisição a uma réplica do Flask, que grava a partida no PostgreSQL e devolve o ID.
3. **Dar um palpite.** Em *Breaker*, o navegador envia `POST /api/guess/{game_id}`. Qualquer réplica pode consultar a partida no banco compartilhado e responder com uma dica ou com `Correct`.

## O que muda entre as unidades

| Aspecto | Unidade I · Docker Compose | Unidade II · K3D e Helm |
| --- | --- | --- |
| Execução | `docker compose up` | `helm upgrade --install` com o chart da aplicação |
| Acesso ao frontend | Porta 3000 do host mapeada para a 80 do NGINX | `kubectl port-forward` para o Service `frontend` |
| Backend | 2 réplicas configuradas no Compose | HPA de 2 a 6 pods com meta de CPU de 60% |
| Descoberta das réplicas | DNS interno do Docker | CoreDNS e Service `backend` do tipo headless |
| Recuperação | Verificações de saúde e reinício com `unless-stopped` | Sondas de prontidão e de vida, Deployments e StatefulSet |
| Persistência | Volume nomeado `pgdata` | PVC `data-postgres-0` de 1 GiB com `local-path` |
| Imagens e atualização | Build local do frontend e do backend, versões configuráveis pelo `.env` | Imagens públicas de `withouttabs` no Docker Hub, versões em [values.yaml](https://github.com/thiago-abarros/guess_game/blob/feature/k3d-helm/k8s/guess-game/values.yaml) |

## Por que essa arquitetura

**Inicialização e rede.** No Compose, o Flask espera o banco ficar saudável. O NGINX espera o Flask. Isso evita encaminhar a primeira requisição enquanto o banco ainda está iniciando. As redes `app` e `data` permitem que o backend acesse o banco sem expor o PostgreSQL ao frontend. Veja [ordem de inicialização](https://docs.docker.com/compose/how-tos/startup-order/) e [redes do Compose](https://docs.docker.com/compose/how-tos/networking/).

**Balanceamento sem afinidade de sessão.** O NGINX distribui as chamadas em [*round-robin*](https://nginx.org/en/docs/http/ngx_http_upstream_module.html). Como o PostgreSQL guarda as partidas, o jogador pode passar de uma réplica para outra sem perder o progresso.

**Descoberta dinâmica no Kubernetes.** O [Service headless](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services) permite que o NGINX descubra os IPs dos pods prontos pelo DNS. Quando o HPA adiciona ou remove réplicas, o proxy atualiza seus destinos sem uma lista fixa de endereços. O [HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) aumenta a capacidade quando a carga cresce e aguarda a estabilização para reduzi-la. A meta de 60% usa como referência os 100m de CPU solicitados por pod.

**Instalação reproduzível.** O [Helm](https://helm.sh/docs/v3/helm/helm_upgrade/) reúne os recursos da aplicação em um chart e centraliza as versões das imagens e os limites de escala. O acesso por [port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/) permite testar o jogo no K3D sem instalar um controlador de Ingress.

**Persistência e disponibilidade.** No Compose, o [volume nomeado](https://docs.docker.com/engine/storage/volumes/) existe independentemente do container. No K3D, o [StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) reutiliza o volume da mesma instância quando recria o pod do PostgreSQL. Como há uma única instância do banco, a API pode ficar indisponível durante a recuperação. No K3D, excluir o cluster também remove os dados locais.

## Como conferir os resultados

- **[Unidade I · Testes de infraestrutura](https://github.com/thiago-abarros/guess_game/tree/atividade-docker-compose#conferir-os-critérios-de-avaliação)** — o comando `make test-infra` verifica distribuição de chamadas, reinício automático e recuperação da partida em um ambiente isolado.
- **[Unidade II · Evidências no K3D](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm#evidências-dos-testes-no-k3d)** — em uma amostra de 500 respostas HTTP 200, cada um dos seis pods atendeu 83 ou 84 chamadas. Os registros também mostram a recuperação de uma partida após a recriação do PostgreSQL e o retorno automático de seis para duas réplicas depois da carga.
