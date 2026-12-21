# Guess Game no K3D com Helm

Abra **[http://localhost:3000](http://localhost:3000/)** após iniciar o port-forward do frontend. O navegador usa a mesma porta para o React e para a API. Apenas o frontend recebe tráfego do host.

O [chart Helm](k8s/guess-game/) reúne os recursos da unidade II. O [guia do Docker Compose](COMPOSE.md) documenta a unidade I. As duas instalações são independentes e usam a mesma porta por padrão. Os fontes do [jogo original](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1) permanecem intactos.

O chart baixa as imagens públicas do Docker Hub para AMD64 e ARM64. Não é preciso fazer login, compilar o projeto ou importar imagens no K3D.

| Componente | Imagem |
| --- | --- |
| React e NGINX | [withouttabs/guess-game-frontend:2.0.0](https://hub.docker.com/r/withouttabs/guess-game-frontend/tags) |
| Flask | [withouttabs/guess-game-backend:2.0.0](https://hub.docker.com/r/withouttabs/guess-game-backend/tags) |
| PostgreSQL | [withouttabs/guess-game-postgres:16.16-bookworm](https://hub.docker.com/r/withouttabs/guess-game-postgres/tags) |

## Executar na OVA do curso

Use o terminal da [máquina do curso](https://storage.googleapis.com/iec-containers-orquestration/iec-containers.zip) ou um ambiente com Docker ativo, Git, K3D 5, kubectl e Helm 3. A instalação requer internet para baixar imagens públicas. A validação local usou K3D 5.8.3, K3s 1.31.5 e Helm 3.19.0.

```sh
git clone --branch feature/k3d-helm https://github.com/thiago-abarros/guess_game.git
cd guess_game
docker version
k3d version
kubectl version --client
helm version
k3d cluster list
```

Crie o cluster uma única vez. Se já houver um cluster K3D ativo na OVA, pule a criação e selecione o contexto dele com `kubectl config use-context k3d-NOME`, substituindo NOME pelo nome listado.

```sh
k3d cluster create guess-game
kubectl config use-context k3d-guess-game
```

Confirme que o contexto é o do K3D e instale o chart na raiz do repositório. Use um namespace exclusivo por instalação. O K3s padrão inclui CoreDNS, Metrics Server e a classe de armazenamento local-path.

```sh
kubectl config current-context
kubectl get nodes
kubectl get storageclass local-path
kubectl -n kube-system rollout status deployment/metrics-server --timeout=3m
helm upgrade --install game ./k8s/guess-game -n guess --create-namespace --wait --timeout 10m
kubectl -n guess get pods,svc,pvc,hpa
helm test game -n guess --logs
kubectl -n guess port-forward svc/frontend 3000:80
```

Mantenha o terminal aberto. No navegador da mesma máquina em que executou o port-forward, abra [Create a Game](http://localhost:3000/maker), crie uma palavra e copie o **Game ID**. Em [Breaker](http://localhost:3000/breaker), informe o ID e a palavra. O resultado esperado é **Correct**. A [saúde da API](http://localhost:3000/api/health) deve retornar `{"status":"ok"}`.

Se o navegador estiver no host e o terminal na VM, execute no host `ssh -N -L 3000:127.0.0.1:3000 USUARIO@IP_DA_VM` com os dados de acesso à VM e mantenha a conexão aberta. Se a porta 3000 estiver ocupada, use `8080:80` no port-forward e abra http://localhost:8080 na mesma máquina. Repita o port-forward após a substituição do pod frontend.

## Componentes e tráfego

| Recurso | Função |
| --- | --- |
| Deployment e Service frontend | O NGINX na porta 80 serve o React compilado com Node 18. O fallback para index.html permite abrir /maker e /breaker diretamente. |
| ConfigMap nginx e Service backend | O NGINX remove o prefixo /api/ e distribui as chamadas em round-robin. O Service headless retorna os IPs dos pods prontos pelo CoreDNS. O NGINX lê o DNS do pod e atualiza os destinos a cada 5 segundos. |
| Deployment backend | Cada pod espera o Postgres com pg_isready e executa Flask em Python 3.12 com Gunicorn na porta 5000. O processo serializa a criação da tabela no banco compartilhado. |
| HPA backend | O Metrics Server fornece o consumo de CPU. A meta média é 60% da solicitação de 100m por pod, com mínimo de 2 e máximo de 6 réplicas. |
| StatefulSet e Service postgres | Um Postgres 16 na porta 5432 guarda as partidas no PVC data-postgres-0 de 1 GiB. O volume local sobrevive à troca do pod no mesmo nó. A instância única fica temporariamente indisponível durante reinícios. |
| Secret game-db | O Helm gera uma senha na primeira instalação e a reutiliza nas atualizações. O Secret e o PVC permanecem após a desinstalação. |

O Kubernetes reinicia containers que encerram e os controladores repõem pods removidos. As sondas de prontidão verificam o banco, a API e o caminho pelo proxy. As sondas de vida verificam o Flask e o NGINX separadamente. Ao encerrar, o pod Flask aguarda 12 segundos para o NGINX atualizar os destinos. A aplicação dispensa Ingress e afinidade de sessão.

## Verificar funcionamento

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
kubectl -n guess describe hpa backend
kubectl -n guess get pods -o wide
kubectl -n guess logs deploy/frontend --tail=500 | awk '/status=200 upstream=10/{print $NF}' | sort | uniq -c
```

Compare os IPs dos campos upstream com os pods backend. No teste local o HPA passou de 2 para 4 e depois 6 réplicas. Para encerrar a observação, use Ctrl+C.

### Persistência

Crie uma partida e guarde o ID. Mantenha o port-forward ativo e execute os comandos abaixo em outro terminal. A atualização do DNS pode levar alguns segundos após a recriação do banco. O último comando aguarda a recuperação da API por até um minuto. Se estiver usando a porta 8080, ajuste a URL.

```sh
kubectl -n guess delete pod postgres-0
kubectl -n guess rollout status statefulset/postgres --timeout=3m
kubectl -n guess get pvc
curl -fsS --retry 30 --retry-delay 2 --retry-connrefused http://localhost:3000/api/health
```

Quando a API retornar `{"status":"ok"}`, volte a Breaker e acerte a palavra com o mesmo ID.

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

Interrompa o port-forward com Ctrl+C. Para remover a aplicação mantendo as partidas no cluster, use `helm uninstall game -n guess`. Reinstale com o mesmo nome e namespace. Excluir o namespace ou o cluster remove também os dados locais. Use `k3d cluster delete guess-game` somente para descartar um cluster dedicado à atividade.
