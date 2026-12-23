# Guess Game no K3D com Helm

Abra **[http://localhost:3000](http://localhost:3000/)** após iniciar o port-forward do frontend. O navegador usa a mesma porta para o React e para a API. Apenas o frontend recebe tráfego do host.

Esta é a entrega da **Unidade II**. O [chart Helm](k8s/guess-game/) instala o jogo no K3D. Em *Maker*, uma pessoa escolhe uma palavra e recebe um ID. Em *Breaker*, outra usa o ID para enviar palpites. As réplicas compartilham o banco, então podem atender requisições da mesma partida. Os fontes do [jogo original](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1) foram preservados.

[Instalação](#executar-na-ova-do-curso) · [URLs](#urls-e-teste-rápido) · [Comandos](#comandos-de-operação) · [Arquitetura](#componentes-e-tráfego) · [Testes](docs/testes.md) · [Evidências](#evidências-dos-testes-no-k3d)

O chart baixa as imagens públicas do Docker Hub para AMD64 e ARM64. Não é preciso fazer login, compilar o projeto ou importar imagens no K3D.

| Componente | Imagem |
| --- | --- |
| React e NGINX | [withouttabs/guess-game-frontend:2.0.0](https://hub.docker.com/r/withouttabs/guess-game-frontend/tags) |
| Flask | [withouttabs/guess-game-backend:2.0.0](https://hub.docker.com/r/withouttabs/guess-game-backend/tags) |
| PostgreSQL | [withouttabs/guess-game-postgres:16.16-bookworm](https://hub.docker.com/r/withouttabs/guess-game-postgres/tags) |

## Executar na OVA do curso

Use o terminal da [máquina do curso](https://storage.googleapis.com/iec-containers-orquestration/iec-containers.zip) ou um ambiente com Docker ativo, Git, curl, K3D 5, kubectl e Helm 3. A instalação requer internet para baixar imagens públicas. A validação local usou K3D 5.8.3, K3s 1.31.5 e Helm 3.19.0.

### Verificar as ferramentas

Na OVA, use o K3D do curso. Execute os comandos no terminal da máquina que hospeda o Docker. Confira se `docker version` mostra o cliente e o servidor. Se faltar um dos utilitários de Kubernetes, abra o bloco de instalação correspondente e repita a verificação. Se já tiver tudo instalado, siga para [Baixar o projeto](#baixar-o-projeto).

```sh
git --version
curl --version
docker version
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
<summary>Instalar o Helm 3 no Linux</summary>

Execute `helm version --short`. Se a saída começar com `v3.`, siga para [Baixar o projeto](#baixar-o-projeto). Se a VM Linux não tiver o Helm 3, use o bloco abaixo. Ele instala o [binário oficial do Helm 3](https://helm.sh/docs/v3/intro/install/) em `~/.local/helm3/bin`, sem `sudo`. A versão é a mesma usada nos testes. O bloco requer `curl`, `tar`, `gzip` e os utilitários do GNU coreutils.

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

Confira se aparecem `OK` e `v3.19.0` com o identificador da compilação. Se abrir outro terminal e o comando não for encontrado, execute `export PATH="$HOME/.local/helm3/bin:$PATH"` antes de usar o Helm.

</details>

### Baixar o projeto

Comece em uma pasta sem um diretório `guess_game` preexistente. Se já estiver na raiz da branch `feature/k3d-helm`, pule este bloco. Todos os comandos seguintes partem da raiz do projeto.

```sh
git clone --single-branch --branch feature/k3d-helm https://github.com/thiago-abarros/guess_game.git
cd guess_game
```

### Preparar o cluster

Para criar um cluster dedicado, execute o bloco abaixo uma única vez. Se `guess-u2` já existir, pule a criação. Se estiver parado, use `k3d cluster start guess-u2` antes de selecionar o contexto. Para aproveitar outro cluster ativo da OVA, substitua o bloco por `kubectl config use-context k3d-NOME`, trocando `NOME` pelo nome mostrado em `k3d cluster list`.

```sh
k3d cluster create guess-u2
kubectl config use-context k3d-guess-u2
```

### Instalar e iniciar

Confirme o contexto e aguarde o Metrics Server. O K3s padrão inclui CoreDNS, Metrics Server e a classe de armazenamento local-path. Use o namespace `guess` exclusivamente para esta instalação.

```sh
kubectl config current-context
kubectl get nodes
kubectl get storageclass local-path
kubectl -n kube-system rollout status deployment/metrics-server --timeout=3m
helm upgrade --install game ./k8s/guess-game -n guess --create-namespace --wait --timeout 10m
kubectl -n guess get pods,svc,pvc,hpa
helm test game -n guess --logs
```

Espere `STATUS: deployed`, PVC `Bound` e `Phase: Succeeded`. O HPA pode mostrar `<unknown>` até a primeira coleta de CPU. Para acessar o frontend, execute o comando abaixo e **mantenha o terminal aberto**.

```sh
kubectl -n guess port-forward svc/frontend 3000:80
```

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

Se a porta 3000 estiver ocupada, use `kubectl -n guess port-forward svc/frontend 8080:80` e acesse [localhost:8080](http://localhost:8080/). Repita o port-forward se o pod do frontend for substituído.

### Navegador no host e K3D na VM

Se o navegador estiver na própria VM, use as URLs locais. Para usar o navegador do host com SSH ativo na VM, abra outro terminal no host e execute `ssh -N -L 3000:127.0.0.1:3000 USUARIO@IP_DA_VM` com os dados da VM. Mantenha o túnel aberto. A primeira porta é a do host e a última é a usada pelo port-forward na VM.

## Comandos de operação

Use outro terminal na raiz do projeto. Se instalou as ferramentas nos diretórios locais acima, execute `export PATH="$HOME/.local/guess/bin:$HOME/.local/helm3/bin:$PATH"` nessa janela.

| Ação | Comando |
| --- | --- |
| Confirmar o cluster | `kubectl config current-context` |
| Conferir serviços, pods, armazenamento e escala | `kubectl -n guess get pods,svc,pvc,hpa` |
| Consultar o NGINX | `kubectl -n guess logs deploy/frontend --tail=50` |
| Consultar os processos Flask | `kubectl -n guess logs -l app=backend -c flask --tail=50` |
| Conferir CPU e memória | `kubectl -n guess top pods` |
| Acompanhar o HPA | `kubectl -n guess get hpa backend -w` |
| Repetir o teste funcional | `helm test game -n guess --logs` |
| Atualizar a instalação | `helm upgrade game ./k8s/guess-game -n guess --wait --timeout 10m` |
| Consultar revisões | `helm history game -n guess` |
| Encerrar o acesso local | Ctrl+C no terminal do port-forward |
| Remover a aplicação preservando o PVC e o Secret | `helm uninstall game -n guess` |

## Componentes e tráfego

![Arquitetura do Guess Game no K3D com acesso pelo frontend, balanceamento, HPA e armazenamento persistente](k8s/arquitetura.svg)

As setas verdes mostram o caminho das requisições e dos dados. As azuis mostram como o NGINX descobre os pods prontos e como o HPA ajusta o número de réplicas do backend.

| Recurso | Função |
| --- | --- |
| Deployment e Service frontend | O NGINX na porta 80 serve o React compilado com Node 18. O fallback para index.html permite abrir /maker e /breaker diretamente. |
| ConfigMap nginx e Service backend | O NGINX remove o prefixo /api/ e distribui as chamadas em round-robin. O Service headless retorna os IPs dos pods prontos pelo CoreDNS. O NGINX lê o DNS do pod e atualiza os destinos a cada 5 segundos. |
| Deployment backend | Cada pod espera o Postgres com pg_isready e executa Flask em Python 3.12 com Gunicorn na porta 5000. O processo serializa a criação da tabela no banco compartilhado. |
| HPA backend | O Metrics Server fornece o consumo de CPU. A meta média é 60% da solicitação de 100m por pod, com mínimo de 2 e máximo de 6 réplicas. |
| StatefulSet e Service postgres | Um Postgres 16 na porta 5432 guarda as partidas no PVC data-postgres-0 de 1 GiB. O volume local sobrevive à troca do pod no mesmo nó. A instância única fica temporariamente indisponível durante reinícios. |
| Secret game-db | O Helm gera uma senha na primeira instalação e a reutiliza nas atualizações. O Secret e o PVC permanecem após a desinstalação. |

O Kubernetes reinicia containers que encerram e os controladores repõem pods removidos. As sondas de prontidão verificam o banco, a API e o caminho pelo proxy. As sondas de vida verificam o Flask e o NGINX separadamente. Ao encerrar, o pod Flask aguarda 12 segundos para o NGINX atualizar os destinos. A aplicação dispensa Ingress e afinidade de sessão.

### Decisões técnicas

- **Acesso por uma porta.** O [port-forward do kubectl](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/) liga a porta local ao frontend. O navegador usa a mesma origem para o React e para `/api/`, dispensando Ingress.
- **Balanceamento no NGINX.** O [Service headless](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services) permite descobrir os IPs dos pods pelo DNS. A [configuração do proxy](k8s/guess-game/default.conf.template) usa a resolução dinâmica do [NGINX upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) para acompanhar mudanças nas réplicas sem fixar IPs.
- **Escala por CPU.** O [HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) compara a utilização média com a solicitação de CPU. O [Deployment](k8s/guess-game/templates/backend.yaml) deixa a quantidade de réplicas sob controle do HPA para que uma atualização do Helm não redefina a escala.
- **Estado compartilhado.** O [StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) permite reutilizar o volume da instância do PostgreSQL após a recriação do pod. Assim, uma partida continua disponível mesmo se outra réplica atender o próximo palpite. O volume local não protege contra a perda do nó.
- **Instalação e atualização.** O [Helm](https://helm.sh/docs/v3/helm/helm_upgrade/) permite instalar ou atualizar a mesma release. O [arquivo de valores](k8s/guess-game/values.yaml) centraliza versões das imagens e limites de escala.

## Verificar funcionamento

O [guia de casos de teste](docs/testes.md) inclui os comandos para criar uma partida pelo terminal, conferir os identificadores do banco, validar atualizações e interpretar os resultados.

O comando `helm test game -n guess --logs` acessa as três páginas e a API pelo Service frontend, cria uma partida e verifica um palpite errado e outro correto. O resultado esperado é `Phase: Succeeded`.

### Autoescala e balanceamento

Em outro terminal, observe o HPA. A primeira amostra de CPU pode demorar cerca de um minuto. Aguarde a substituição de `<unknown>` por uma porcentagem.

```sh
kubectl top nodes
kubectl -n guess get hpa backend -w
```

Em um terceiro terminal, na raiz do projeto, execute o teste de carga de dois minutos. O pod temporário usa BusyBox para enviar requisições ao frontend. O número de réplicas depende da CPU observada. Após o fim da carga, o HPA aguarda a janela de estabilização antes de reduzir as réplicas.

```sh
sh k8s/carga.sh
```

Durante a carga, assim que as novas réplicas estiverem prontas, interrompa apenas a observação do HPA com Ctrl+C. No mesmo terminal, confira os eventos e conte as respostas por destino.

```sh
kubectl -n guess describe hpa backend
kubectl -n guess get pods -o wide
kubectl -n guess logs deploy/frontend --tail=500 | awk '/GET \/api\/health .*status=200 upstream=10/{print $NF}' | sort | uniq -c
```

Compare os IPs do campo `upstream` com os pods do backend. O comando examina as últimas 500 linhas do NGINX. A soma pode ser menor que 500 se houver outras rotas ou códigos HTTP nessa amostra.

### Redução automática após a carga

Quando `sh k8s/carga.sh` terminar, deixe o jogo sem tráfego adicional. Observe os pods prontos até o Deployment voltar a `2/2`. A [janela padrão de estabilização do Kubernetes](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/#default-behavior) é de cinco minutos para a redução. O tempo desde o fim do teste varia com as amostras de CPU e as recomendações recentes do HPA.

```sh
kubectl -n guess get deployment backend -w
```

Enquanto aguarda, use `kubectl -n guess describe hpa backend` em outro terminal. A condição `ScaleDownStabilized` indica que o HPA ainda considera recomendações anteriores mais altas.

Após o retorno a `2/2`, pressione Ctrl+C. Confirme o mínimo de duas réplicas e procure o evento `SuccessfulRescale` com `New size: 2` e CPU abaixo da meta. O evento inicial de criação de duas réplicas tem outro motivo.

```sh
kubectl -n guess get hpa backend
kubectl -n guess get events --field-selector reason=SuccessfulRescale --sort-by=.lastTimestamp
kubectl -n guess get pods -l app=backend
```

### Persistência

Crie uma partida e guarde o ID. Mantenha o port-forward ativo e execute os comandos abaixo em outro terminal. A atualização do DNS pode levar alguns segundos após a recriação do banco. O último comando aguarda a recuperação da API por até um minuto. Se estiver usando a porta 8080, ajuste a URL.

```sh
kubectl -n guess delete pod postgres-0
kubectl -n guess rollout status statefulset/postgres --timeout=3m
kubectl -n guess get pvc
curl -fsS --retry 30 --retry-delay 2 --retry-connrefused http://localhost:3000/api/health
```

Quando a API retornar `{"status":"ok"}`, volte a Breaker e acerte a palavra com o mesmo ID.

## Evidências dos testes no K3D

O teste usou um cluster K3D local novo, criado para validar o [commit 8192939](https://github.com/thiago-abarros/guess_game/commit/8192939d2bc51601583ff971bc7b829373408f15). O cluster baixou as três imagens públicas da conta `withouttabs`. O `helm test` terminou com **Succeeded** após verificar as páginas, a API, a criação da partida e dois palpites. [Ver instalação, downloads e teste do Helm](k8s/evidencias/01-instalacao.log).

Os três primeiros quadros resumem essa execução. O quarto mostra um novo teste que acompanhou o HPA até o retorno ao mínimo. Os horários estão em UTC.

### 1. Autoescala do backend

Os avisos iniciais registram que o Metrics Server ainda não tinha amostras. O teste começou com **2 pods prontos** e CPU média de 2%. Quando a CPU média ultrapassou a meta de 60%, o HPA solicitou primeiro 4 e depois 6 réplicas. O percentual usa como referência os 100m de CPU solicitados por pod. Por isso pode ultrapassar 100%.

![Amostras de CPU e evolução de 2 para 4 e 6 pods prontos](k8s/evidencias/02-hpa.svg)

[Ver medições e eventos SuccessfulRescale](k8s/evidencias/02-hpa.log). Em cada horário, a primeira linha mostra o HPA e a segunda mostra o Deployment. O quadro usa a coluna READY do Deployment para contar os pods prontos.

### 2. Balanceamento do NGINX

Com os seis pods prontos, cada réplica respondeu a **83 ou 84 das 500 chamadas** a `GET /api/health`. Todas retornaram HTTP 200. A contagem usa o IP de destino registrado pelo NGINX e a lista de IPs dos pods no mesmo momento.

![Distribuição de 500 respostas HTTP 200 pelos seis IPs do backend](k8s/evidencias/03-balanceamento.svg)

[Ver pods, IPs e contagens](k8s/evidencias/03-balanceamento.log) · [Conferir as 500 linhas do NGINX](k8s/evidencias/03-nginx.log)

### 3. Persistência do PostgreSQL

A API criou a partida `td3rA349` antes da exclusão de `postgres-0`. O StatefulSet recriou o pod com o mesmo nome e **outro UID**. O PVC continuou ligado ao mesmo volume. Após a recuperação, a API aceitou o palpite `vento` para o ID original e retornou `{"result":"Correct"}`.

![Dois UIDs de pod, mesmo volume e partida recuperada após a recriação](k8s/evidencias/04-persistencia.svg)

[Ver requisições, respostas e identificadores antes e depois](k8s/evidencias/04-persistencia.log)

### 4. Retorno ao mínimo após a carga

Repetimos o teste no cluster `guess-retorno` com o [chart do commit dd778e7](https://github.com/thiago-abarros/guess_game/tree/dd778e78e0b8a18c7e0324541fe0f640ddb8c1f3/k8s/guess-game). A coleta começou com 2 pods prontos e registrou o aumento para 4 e depois 6. O script de carga terminou com sucesso.

Às 20:59:55 UTC, o HPA ainda mantinha 6 réplicas, mesmo com CPU média de 1% para uma meta de 60%. O [registro da janela de estabilização](k8s/evidencias/05-estabilizacao.log) mostra a condição `ScaleDownStabilized`.

Às 21:04:39 UTC, **o HPA reduziu automaticamente o backend de 6 para 2 réplicas**. O evento `SuccessfulRescale` registrou `All metrics below target`. Passaram-se 5 min e 19 s desde o fim observado da carga às 20:59:20 UTC. O gráfico usa os pods prontos do Deployment. Às 21:05:03 UTC, tanto o HPA quanto o Deployment já indicavam duas réplicas.

![Ciclo de autoescala do backend com 2, 4 e 6 pods prontos e retorno a 2 após a carga](k8s/evidencias/05-retorno.svg)

[Ver série de CPU, réplicas, eventos do HPA e estado final dos pods](k8s/evidencias/05-retorno.log)

## Atualizar e diagnosticar

Altere em [values.yaml](k8s/guess-game/values.yaml) apenas o campo do componente desejado. Use `backend.tag` para o Flask, `frontend.tag` para o NGINX com React e `postgres.image` para a referência completa do banco. Escolha tags já publicadas. Mantenha o Postgres na versão principal 16 até planejar uma migração com backup.

```sh
helm lint ./k8s/guess-game
helm upgrade game ./k8s/guess-game -n guess --wait --timeout 10m
helm test game -n guess --logs
helm history game -n guess
```

Se a instalação demorar, consulte `kubectl -n guess get events --sort-by=.lastTimestamp`. Para ImagePullBackOff, confira a tag e o acesso público ao Docker Hub. Para PVC pendente, confira a classe local-path. Se a CPU permanecer desconhecida, verifique `kubectl -n kube-system logs deploy/metrics-server` e `kubectl top pods -n guess`.

## Encerrar

Interrompa o port-forward com Ctrl+C. Para remover a aplicação mantendo as partidas no cluster, use `helm uninstall game -n guess`. Para voltar, repita [Instalar e iniciar](#instalar-e-iniciar) no mesmo cluster e namespace. Excluir o namespace ou o cluster remove também os dados locais. Use `k3d cluster delete guess-u2` somente para descartar um cluster dedicado à atividade.
