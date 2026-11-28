PYTHON ?= python
COMPOSE = docker compose --env-file infra/service.env -f infra/docker-compose-service.yml
ACCOUNT ?=

.PHONY: up down ps logs user-create service-up service-down service-ps

up: service-up
down: service-down
ps: service-ps

service-up:
	$(PYTHON) infra/service/bootstrap.py
	$(COMPOSE) up -d --build --wait server ui

service-down:
	$(COMPOSE) down

service-ps:
	$(COMPOSE) ps -a

logs:
	$(COMPOSE) logs --tail 100 -f server ui config-postgres

user-create:
	$(if $(strip $(ACCOUNT)),,$(error Set ACCOUNT: make user-create ACCOUNT=login))
	$(COMPOSE) exec server python -m atropos_ui.config_db create-user --username "$(ACCOUNT)"
