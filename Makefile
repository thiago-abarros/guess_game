.PHONY: help setup up down urls status logs check play test test-backend test-frontend test-e2e test-infra

help:
	@printf '%s\n' \
		'make setup   Prepara o .env, constrói as imagens e inicia o jogo.' \
		'make up      Inicia os serviços e aguarda a prontidão.' \
		'make urls    Mostra os endereços publicados no host.' \
		'make status  Lista os containers e seu estado de saúde.' \
		'make check   Consulta a API Flask pelo NGINX.' \
		'make play    Simula uma partida com dois palpites pelo NGINX.' \
		'make test    Executa todos os testes da aplicação.' \
		'make test-backend  Executa os testes Python com pytest.' \
		'make test-frontend Executa os testes React com Jest.' \
		'make test-e2e      Executa os testes Cypress no navegador.' \
		'make test-infra    Verifica balanceamento e reinícios em containers isolados.' \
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

test: test-backend test-frontend test-e2e test-infra

test-backend:
	docker compose run --rm --build --no-deps backend-tests

test-frontend:
	docker compose run --rm --build --no-deps frontend-tests

test-e2e:
	docker compose up -d --wait db backend frontend
	docker compose run --rm --build --no-deps e2e-tests

test-infra:
	python3 scripts/check_infrastructure.py

logs:
	docker compose logs --tail=50

down:
	docker compose down
