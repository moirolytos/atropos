# Atropos

Atropos обнаруживает изменения в метриках, рассчитывает детекторы на исторических данных и отслеживает новые точки по мере поступления. В веб-интерфейсе можно подключить Prometheus, VictoriaMetrics, InfluxDB или ClickHouse, настроить метрики и детекторы и проверить результаты.

## Запуск

Понадобятся Docker с Linux-контейнерами, Docker Compose 2.30+ и Python 3.12+ для создания внутреннего секрета.

1. Скопируйте [infra/service.env.example](infra/service.env.example) в `infra/service.env` и задайте уникальный `ATROPOS_CONFIG_PASSWORD`.
2. Из корня репозитория запустите стек и создайте первую учётную запись. Замените `operator` на нужный логин. Команда предложит ввести пароль длиной от 12 символов.

   ```sh
   python infra/service/bootstrap.py
   docker compose --env-file infra/service.env -f infra/docker-compose-service.yml up -d --build --wait server ui
   docker compose --env-file infra/service.env -f infra/docker-compose-service.yml exec server python -m atropos_ui.config_db create-user --username operator
   ```

   С GNU Make доступны `make up` и `make user-create ACCOUNT=operator`.

3. Откройте [интерфейс](http://localhost:8501), войдите и добавьте подключение на странице «Источники данных».

## Развёртывание

- Compose запускает PostgreSQL 17, применяет [SQL-миграции](detectors/apps/services/migrations), затем запускает вычислительный сервер и Streamlit UI.
- UI, [health endpoint бэкенда](http://localhost:8000/healthz) и PostgreSQL слушают только loopback хоста. Для доступа к UI снаружи настройте HTTPS на обратном прокси.
- PostgreSQL хранит учётные записи, конфигурацию источников, наборы метрик и сохранённые результаты. `make down` сохраняет том базы. Состояние live-детекторов хранится в памяти бэкенда и сбрасывается при его перезапуске.
- Если источнику нужны токен или пароль, укажите имя переменной в UI и добавьте значение в `infra/runtime.env` по [примеру](infra/runtime.env.example). После изменений повторите `make up`. Для источника на хосте сервисы заменяют loopback-адрес на `host.docker.internal`.
- Токен [внутреннего API](ui/RUNTIME_API.md) создаётся локально в `infra/service/.runtime/token` и монтируется в UI и бэкенд.
