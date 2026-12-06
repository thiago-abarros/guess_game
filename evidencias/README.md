# Evidências da atividade

As capturas `01` a `05` foram feitas no navegador com a aplicação em `http://localhost:3000/`. A partida de demonstração foi criada com a palavra `vento`, recebeu um palpite incorreto e terminou com `Result: Correct`.

| Requisito demonstrado | Print |
| --- | --- |
| Frontend React servido pelo NGINX | [Página inicial](01-inicio.jpg) |
| Criação de partida | [Formulário](02-criar-partida.jpg) · [ID criado](03-partida-criada.jpg) |
| Jogo funcional com Postgres | [Dica após erro](04-palpite-incorreto.jpg) · [Resposta correta](05-palpite-correto.jpg) |
| Quatro containers saudáveis e URLs | [Serviços e endereços](10-servicos.jpg) |
| Balanceamento do NGINX | [Oito requisições distribuídas](11-balanceamento.jpg) |
| Reinício automático e persistência | [Recuperação dos três serviços](12-reinicios.jpg) |

Os prints `10` a `12` mostram quadros de leitura gerados a partir das saídas reais de `make status`, `make urls` e `make test-infra`. Os arquivos [06-teste-infra.log](06-teste-infra.log), [07-servicos.log](07-servicos.log) e [08-urls.log](08-urls.log) guardam a saída integral. O [09-partida-cli.log](09-partida-cli.log) registra também `make play`. As páginas HTML de mesmo número permitem abrir os quadros no navegador.

Para reproduzir as verificações em outro ambiente, inicie o projeto com `make setup` e execute `make status`, `make urls`, `make play` e `make test-infra`. O teste de infraestrutura usa um projeto Compose e um volume próprios, que são removidos ao terminar.
