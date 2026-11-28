from dataclasses import dataclass

import streamlit as st

from atropos_ui.clients import (
    ApiError,
    PrometheusClient,
    ServerClient,
    check_datasource,
)
from atropos_ui.models import Datasource
from atropos_ui.service_api import AccountStore, DatasourceService


@dataclass
class Context:
    store: AccountStore

    @property
    def datasources(self) -> DatasourceService:
        return DatasourceService(self.store, checker=check_datasource)

    def source_client(self, source: Datasource):
        if not source.prometheus_compatible:
            raise ApiError("Редактор PromQL поддерживает только VictoriaMetrics и Prometheus.")
        return PrometheusClient(source.url, datasource=source)

    def server_client(self):
        settings = self.store.settings()
        return ServerClient(settings.server_url, settings.server_token_env)


def configuration_store() -> AccountStore:
    identity = st.session_state.get('identity')
    if not identity:
        raise ValueError('Требуется авторизация.')
    return AccountStore(identity)


def context() -> Context:
    return Context(configuration_store())
