# Casos de teste do Guess Game

[Voltar à instalação e às URLs](../README.md) · [Evidências da Unidade II](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm/k8s/evidencias)

Use um ambiente de teste. Os comandos de recuperação interrompem serviços temporariamente e os de carga consomem CPU. Mantenha o port-forward do K3D aberto em outro terminal. Confira o contexto com `kubectl config current-context` antes de alterar recursos.

## 1. Partida pela API nas duas unidades

O exemplo usa curl e Python 3 para extrair o ID. Rode o bloco na mesma janela em que fará a verificação de persistência. Ele usa a porta 3000. Se o frontend estiver na porta 8080, execute primeiro `export BASE_URL=http://localhost:8080`. Para voltar à porta padrão, use `unset BASE_URL`.

```sh
base=${BASE_URL:-http://localhost:3000}
curl -fsS "$base/api/health"
resposta=$(curl -fsS -H 'Content-Type: application/json' -d '{"password":"vento"}' "$base/api/create")
id=$(printf '%s' "$resposta" | python3 -c 'import json,sys; print(json.load(sys.stdin)["game_id"])')
echo "Game ID $id"
curl -fsS -H 'Content-Type: application/json' -d '{"guess":"lento"}' "$base/api/guess/$id"
curl -fsS -H 'Content-Type: application/json' -d '{"guess":"vento"}' "$base/api/guess/$id"
```

| Etapa | Resultado esperado |
| --- | --- |
| GET `/api/health` | HTTP 200 e `{"status":"ok"}` |
| POST `/api/create` | Um ID novo, salvo na variável `id` |
| POST `/api/guess/$id` com `lento` | Resultado iniciado por `Incorrect` com uma dica |
| POST `/api/guess/$id` com `vento` | `{"result":"Correct"}` |

Se uma partida criada em um ambiente não aparecer no outro, confira a porta. Compose e K3D não compartilham o banco.

## 2. Unidade I · Docker Compose

### Testes automatizados

Em `guess-compose`, use GNU Make e o Docker ativo. O teste de infraestrutura também precisa de Python 3 no host. O Cypress baixa a imagem do navegador na primeira execução e grava partidas no banco da aplicação.

| Comando | Verificação | Resultado esperado |
| --- | --- | --- |
| `make status` | Saúde dos serviços | Quatro containers saudáveis |
| `make check` | Flask pelo NGINX | `{"status":"ok"}` |
| `make play` | Partida com erro e acerto | Dica e resultado `Correct` |
| `make test-backend` | Testes Python com pytest | 2 testes aprovados |
| `make test-frontend` | Componentes React com Jest | 6 testes aprovados |
| `make test-e2e` | Fluxos no navegador com Cypress | 2 testes aprovados |
| `make test-infra` | Distribuição de 8 chamadas e falhas de backend, banco e proxy | As duas réplicas recebem tráfego, os serviços reiniciam e a partida permanece disponível |
| `make test` | Executa as quatro suítes acima | Todas terminam sem erro |

O [teste de infraestrutura](https://github.com/thiago-abarros/guess_game/blob/atividade-docker-compose/scripts/check_infrastructure.py) cria um projeto isolado, usa uma porta dinâmica e remove os recursos de teste ao final.

### Persistência após recriar os containers

Depois do caso 1, execute em `guess-compose`. Se alterou a porta do Compose, mantenha o mesmo `HTTP_PORT` no `.env`.

```sh
docker compose down
docker compose up -d --wait
curl -fsS -H 'Content-Type: application/json' -d '{"guess":"vento"}' "$base/api/guess/$id"
```

O resultado deve ser `Correct`. A opção `-v` do comando `down` excluiria o volume e invalidaria o teste.

## 3. Unidade II · K3D e Helm

Em `guess-k3d`, use o namespace `guess` e a release `game` do README.

### Instalação e atualização

```sh
helm lint --strict ./k8s/guess-game
helm test game -n guess --logs
helm upgrade game ./k8s/guess-game -n guess --wait --timeout 10m
helm test game -n guess --logs
helm history game -n guess
```

O lint deve indicar zero falhas. Os dois testes devem mostrar `Phase: Succeeded`. O histórico deve registrar uma nova revisão com estado `deployed`. Se a atualização substituir o pod do NGINX, reinicie o port-forward antes dos testes por HTTP.

### Recuperação do PostgreSQL

Repita o caso 1 na porta do K3D. Confira o volume e o UID do pod antes e depois. O StatefulSet conserva o nome do pod mesmo quando a instância muda.

```sh
kubectl -n guess get pvc data-postgres-0
kubectl -n guess get pod postgres-0 -o custom-columns=UID:.metadata.uid
kubectl -n guess delete pod postgres-0
kubectl -n guess rollout status statefulset/postgres --timeout=3m
kubectl -n guess get pvc data-postgres-0
kubectl -n guess get pod postgres-0 -o custom-columns=UID:.metadata.uid
curl -fsS --retry 30 --retry-delay 2 --retry-connrefused "$base/api/health"
```

A API pode responder HTTP 500 durante a reconexão. Aguarde `{"status":"ok"}`. O UID deve mudar e a coluna `VOLUME` deve conservar o mesmo valor. Confirme o ID original sem criar outra partida.

```sh
curl -fsS -H 'Content-Type: application/json' -d '{"guess":"vento"}' "$base/api/guess/$id"
```

Espere `Correct`. Se a saúde não voltar, consulte `kubectl -n guess get pods` e `kubectl -n guess logs postgres-0 --tail=50`.

### Autoescala e distribuição das chamadas

**Terminal A.** Aguarde um valor de CPU no lugar de `<unknown>`. O Metrics Server pode levar cerca de um minuto para entregar as primeiras amostras.

```sh
kubectl top nodes
kubectl -n guess get hpa backend -w
```

**Terminal B.** Em `guess-k3d`, execute o gerador de carga. Ele usa um pod temporário com BusyBox para enviar chamadas ao frontend por cerca de dois minutos.

```sh
sh k8s/carga.sh
```

**Durante a carga**, assim que o HPA aumentar as réplicas, pressione Ctrl+C no terminal A para parar apenas a observação. Confira os IPs dos pods prontos e conte os destinos nas últimas 500 linhas do NGINX.

```sh
kubectl -n guess get pods -l app=backend -o wide
kubectl -n guess logs deploy/frontend --tail=500 | awk '/GET \/api\/health .*status=200 upstream=10/{print $NF}' | sort | uniq -c
```

A contagem deve mostrar IPs de várias réplicas. Pode haver menos de 500 respostas se a amostra incluir outras rotas ou códigos HTTP. A [amostra registrada](https://github.com/thiago-abarros/guess_game/blob/feature/k3d-helm/k8s/evidencias/03-balanceamento.log) mostra 83 ou 84 respostas por pod.

**Depois da carga**, deixe a aplicação sem tráfego adicional. Observe o Deployment até voltar a `2/2`.

```sh
kubectl -n guess get deployment backend -w
```

Pressione Ctrl+C e confira as decisões do HPA.

```sh
kubectl -n guess get hpa backend
kubectl -n guess get events --field-selector reason=SuccessfulRescale --sort-by=.lastTimestamp
helm test game -n guess --logs
```

O HPA deve aumentar as réplicas quando a CPU ultrapassar a meta e voltar ao mínimo após a [janela de estabilização](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/#default-behavior), de cinco minutos por padrão. Os valores intermediários e o tempo exato variam. Procure o evento final `New size: 2` com motivo `All metrics below target`. O primeiro evento de duas réplicas indica a aplicação do mínimo inicial. Veja a [série completa](https://github.com/thiago-abarros/guess_game/blob/feature/k3d-helm/k8s/evidencias/05-retorno.log).
