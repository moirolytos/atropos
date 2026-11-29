PYTHON ?= python
LOCAL_COMPOSE := $(wildcard infra/service/.runtime/compose.local.yml)
COMPOSE = docker compose --env-file infra/service.env -f infra/docker-compose-service.yml $(if $(LOCAL_COMPOSE),-f $(LOCAL_COMPOSE))
ACCOUNT ?=

.PHONY: up down ps logs user-create service-up service-down service-ps local-sources-up

up: service-up
down: service-down
ps: service-ps

service-up: $(if $(LOCAL_COMPOSE),local-sources-up)
	$(PYTHON) infra/service/bootstrap.py
	$(COMPOSE) up -d --build --wait server ui

local-sources-up:
	docker start monitoring-influxdb-1 monitoring-victoria-metrics-1

service-down:
	$(COMPOSE) down

service-ps:
	$(COMPOSE) ps -a

logs:
	$(COMPOSE) logs --tail 100 -f server ui config-postgres

user-create:
	$(if $(strip $(ACCOUNT)),,$(error Set ACCOUNT: make user-create ACCOUNT=login))
	$(COMPOSE) exec server python -m atropos_ui.config_db create-user --username "$(ACCOUNT)"
