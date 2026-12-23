# Guess Game · Docker Compose e Kubernetes

No Guess Game, uma pessoa escolhe uma palavra e compartilha o **Game ID**. Outra usa esse código para enviar palpites e receber dicas até acertar. O desafio de infraestrutura é fazer com que a partida continue disponível mesmo quando o próximo palpite chega a outra instância da API.

As duas atividades usam o [mesmo jogo de referência](https://github.com/fams/guess_game/tree/2c159435e19104f7453e2e6001373ba891487de1), preservando os fontes do React e do Flask. A Unidade I executa os serviços com Docker Compose. A Unidade II leva a arquitetura para o Kubernetes e ajusta a quantidade de réplicas conforme a carga.

## Escolha a entrega

| Atividade | Guia de instalação e testes | Arquivos principais |
| --- | --- | --- |
| **Unidade I** | [Docker Compose](https://github.com/thiago-abarros/guess_game/tree/atividade-docker-compose) | [docker-compose.yml](https://github.com/thiago-abarros/guess_game/blob/atividade-docker-compose/docker-compose.yml) · [NGINX](https://github.com/thiago-abarros/guess_game/blob/atividade-docker-compose/frontend/default.conf) |
| **Unidade II** | [Kubernetes no K3D com Helm](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm) | [Chart Helm](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm/k8s/guess-game) · [Diagrama](https://github.com/thiago-abarros/guess_game/blob/feature/k3d-helm/k8s/arquitetura.svg) · [Evidências](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm/k8s/evidencias) |

A branch `main` reúne esta apresentação e os arquivos do Compose. **Para avaliar a Unidade II, abra a branch [`feature/k3d-helm`](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm)**. Ela contém o diretório `k8s/` e os comandos para instalar o jogo sem reconstruir as imagens.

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

**Balanceamento sem afinidade de sessão.** O NGINX distribui as chamadas em *round-robin*. Como o PostgreSQL guarda as partidas, o jogador pode passar de uma réplica para outra sem perder o progresso. No Compose, redes separadas permitem que o backend acesse o banco sem expor o PostgreSQL ao frontend.

**Descoberta dinâmica no Kubernetes.** O Service headless permite que o NGINX descubra os IPs dos pods prontos pelo DNS. Quando o HPA adiciona ou remove réplicas, o proxy atualiza seus destinos sem uma lista fixa de endereços. A meta de 60% usa como referência os 100m de CPU solicitados por pod.

**Instalação reproduzível.** O Helm reúne os recursos da aplicação em um chart e centraliza as versões das imagens e os limites de escala. O acesso por port-forward permite testar o jogo no K3D sem instalar um controlador de Ingress.

**Persistência e disponibilidade.** O volume mantém os dados quando o container ou pod do PostgreSQL é recriado. Como há uma única instância do banco, a API pode ficar indisponível durante a recuperação. No K3D, excluir o cluster também remove os dados locais.

## Como conferir os resultados

- **[Unidade I · Testes de infraestrutura](https://github.com/thiago-abarros/guess_game/tree/atividade-docker-compose#conferir-os-critérios-de-avaliação)** — o comando `make test-infra` verifica distribuição de chamadas, reinício automático e recuperação da partida em um ambiente isolado.
- **[Unidade II · Evidências no K3D](https://github.com/thiago-abarros/guess_game/tree/feature/k3d-helm#evidências-dos-testes-no-k3d)** — em uma amostra de 500 respostas HTTP 200, cada um dos seis pods atendeu 83 ou 84 chamadas. Os registros também mostram a recuperação de uma partida após a recriação do PostgreSQL e o retorno automático de seis para duas réplicas depois da carga.

Após iniciar a entrega escolhida, abra [localhost:3000](http://localhost:3000/). As duas instalações usam essa porta por padrão. Para executá-las ao mesmo tempo, use `8080:80` no port-forward do Kubernetes e abra [localhost:8080](http://localhost:8080/). Cada instalação mantém seu próprio banco de partidas.
