.PHONY: help setup up down urls status logs check play

help:
	@printf '%s\n' \
		'make setup   Prepara o .env, constrói as imagens e inicia o jogo.' \
		'make up      Inicia os serviços e aguarda a prontidão.' \
		'make urls    Mostra os endereços publicados no host.' \
		'make status  Lista os containers e seu estado de saúde.' \
		'make check   Consulta a API Flask pelo NGINX.' \
		'make play    Simula uma partida com dois palpites pelo NGINX.' \
		'make logs    Mostra as últimas 50 linhas de log de cada container.' \
		'make down    Encerra os serviços e preserva as partidas.'

.env:
	cp .env.example .env

setup: .env
	docker compose config --quiet
	docker compose up -d --build --wait
	@$(MAKE) --no-print-directory urls

up:
	docker compose up -d --wait
	@$(MAKE) --no-print-directory urls

urls:
	@address=$$(docker compose port frontend 80) && sh frontend/show-urls.sh "$${address##*:}"

status:
	docker compose ps

check:
	docker compose exec -T frontend wget -qO- http://127.0.0.1/api/health

play:
	@docker compose exec -T backend python -u - < scripts/play.py

logs:
	docker compose logs --tail=50

down:
	docker compose down
