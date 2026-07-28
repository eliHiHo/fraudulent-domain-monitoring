DC := docker compose -f docker/docker-compose.yml

.PHONY: deploy

test:
	 $(DC) run --rm test

build:
	$(DC) build

up:
	$(DC) up server db worker dbeaver grafana demo-daimlertruck demo-ssi-schaefer demo-n-ergie demo-sparkasse-mainfranken

down:
	$(DC) down

start:
	$(DC) start

server_shell:
	$(DC) exec -it server sh

worker_shell:
	$(DC) exec -it worker sh

reset-db:
	rm -rf docker/mariadb
	mkdir docker/mariadb
	touch docker/mariadb/.gitkeep

deploy: build up
