# Разработка и развёртывание

## Локальные команды

Для JavaScript требуются Node.js 22.18+ и pnpm 11.7.0. Для нужных проектов установите Go, Rust/Cargo и `protoc` либо uv с Python 3.11+. Версии и дополнительные инструменты сверяйте с манифестами проектов и [CI](../.github/workflows/ci.yml).

Из корня репозитория:

```sh
pnpm install
pnpm dev
pnpm check
pnpm build
pnpm nx run backend:dev
pnpm nx run ml:dev
pnpm nx run proto:check
pnpm graph
```

`pnpm dev` запускает frontend. `pnpm check` запускает проверки проектов и Protobuf-контрактов. `pnpm build` выполняет сборку проектов с целью `build`. Nx читает цели из `project.json` и кеширует, в частности, сборки Go и frontend.

## Docker Compose

[Конфигурация Compose](../compose.yaml) запускает инфраструктуру и Envoy без профиля. Профили подключают frontend, backend, analytics и ML. Для разработки используются образы PostgreSQL 18, ClickHouse 26.8, RabbitMQ 4 с management UI и RustFS. Встраиваемый агент собирается отдельно. Worker символикации запускается по [инструкции сервиса](../symbolicator/README.md).

```sh
# Все профили
docker compose --profile '*' up --build -d

# Инфраструктура и backend
docker compose --profile backend up --build -d
```

| Сервис | Порты хоста по умолчанию | Переменные переопределения |
| --- | --- | --- |
| Frontend | 3000 | `FRONTEND_PORT` |
| Envoy | 10000 (HTTP), 10001 (device mTLS), 10002 (enrollment HTTPS) | `ENVOY_PORT`, `ENVOY_DEVICE_PORT`, `ENVOY_ENROLLMENT_PORT` |
| Backend | 8080 | `BACKEND_PORT` |
| Analytics | 8081 | `ANALYTICS_PORT` |
| ML | 8082 | `ML_PORT` |
| step-ca | 9001 (HTTPS) | `STEP_CA_PORT` |
| PostgreSQL | 5432 | `POSTGRES_PORT` |
| RabbitMQ | 5672 (AMQP), 15672 (management UI) | `RABBITMQ_PORT`, `RABBITMQ_MANAGEMENT_PORT` |
| ClickHouse | 8123 (HTTP), 9000 (native) | `CLICKHOUSE_HTTP_PORT`, `CLICKHOUSE_NATIVE_PORT` |
| RustFS | 9200 (S3 API), 9201 (консоль) | `RUSTFS_API_PORT`, `RUSTFS_CONSOLE_PORT` |

Переменные Compose можно задавать в окружении или корневом `.env`. Профиль ML публикует порт, а текущая точка входа Python пока не запускает HTTP-сервер.

### Шлюз и сеть

- Для контейнерного frontend за шлюзом установите `FRONTEND_ORIGIN=http://localhost:10000` или фактический origin Envoy. При прямом доступе значение по умолчанию — `http://localhost:3000`.
- Frontend и пользовательские RPC регистрации и входа публичны. Защищённые маршруты используют JWT из cookie. Устройства отправляют `POST /ingest` на `https://localhost:10001` по mTLS. Регистрация с enrollment token и CSR принимает `POST /devices/reg` на `https://localhost:10002`. Шлюз получает идентификаторы устройства и парка из URI SAN проверенного сертификата. Правила маршрутов, сессий и получения корневого сертификата описаны в [Envoy](../envoy/README.md).
- `extra_hosts` направляет имена `frontend`, `backend`, `analytics`, `ml` и `host.docker.internal` на `host-gateway`. Envoy обращается к опубликованным портам хоста, в том числе когда за ними работают локальные процессы вместо контейнеров. При переопределении портов приложений согласуйте их с портами upstream в [конфигурации Envoy](../envoy/envoy.yaml). Адрес `127.0.0.1` внутри контейнера указывает на сам контейнер. На хосте опубликованные порты доступны через `localhost`.
- Инфраструктурные контейнеры доступны по Compose DNS и внутренним портам: `postgres:5432`, `rabbitmq:5672`, `clickhouse:9000`, `rustfs:9100`, `step-ca:9000`. У backend адрес PostgreSQL задаётся через `POSTGRES_HOST` и `POSTGRES_PORT`. В Compose переменная `POSTGRES_PORT` меняет и публикацию, и настройку backend, поэтому при смене порта хоста сохраните `5432` в окружении контейнера backend. Переопределение `STEP_CA_PORT` меняет публикацию, а внутренний адрес CA остаётся `https://step-ca:9000`.
- Локальные реквизиты RabbitMQ по умолчанию — `sparkly` для пользователя, пароля и vhost. Их можно задать до первого запуска через `RABBITMQ_USER`, `RABBITMQ_PASSWORD` и `RABBITMQ_VHOST`. Данные сохраняются в `rabbitmq-data`. С хоста брокер доступен по `localhost:5672`, интерфейс управления — по `http://localhost:15672`.
- step-ca при первом запуске создаёт CA и provisioner устройств. Backend ждёт готовности CA и получает доверенный корень и ключ provisioner через отдельный том только для чтения. Экспорт локальных реквизитов описан в [step-ca](../step-ca/README.md).

### Замена backend или frontend локальным процессом

Для backend поднимите инфраструктуру и frontend, остановите контейнер backend и экспортируйте `STEP_CA_*` по инструкции выше. Пример использует стандартные порты и реквизиты Compose для разработки.

```sh
docker compose --profile frontend up --build -d
docker compose stop backend

POSTGRES_HOST=localhost POSTGRES_PORT=5432 POSTGRES_DB=sparkly \
  POSTGRES_USER=sparkly POSTGRES_PASSWORD=sparkly \
  RABBITMQ_URL=amqp://sparkly:sparkly@localhost:5672/sparkly \
  RUSTFS_ENDPOINT_URL=http://localhost:9200 RUSTFS_REGION=us-east-1 \
  RUSTFS_ACCESS_KEY=rustfs-access-key-unsafe RUSTFS_SECRET_KEY=rustfs-secret-key-unsafe \
  JWKS_MASTER_KEY=sparkly-local-development-only PORT=8080 pnpm nx run backend:dev
```

Локальный сервер должен слушать `0.0.0.0` или доступный Docker интерфейс хоста. Если frontend тоже выполняется на хосте и должен быть доступен через Envoy, остановите его контейнер и используйте `pnpm nx run frontend:dev -- --host 0.0.0.0 --port 3000`.

## Kubernetes

[Helm-чарт Sparkly](../charts/sparkly/README.md) развёртывает Envoy, frontend, backend и analytics для `sparkly.run`. Трафик для `ingest.devices.sparkly.run` и `enroll.devices.sparkly.run` передаётся по SNI TCP passthrough до Envoy. Для установки нужны предоставленные оператором PostgreSQL, ClickHouse, RabbitMQ, S3-совместимое хранилище и step-ca. Сертификаты подключаются через Kubernetes Secrets. Параметры, требования и порядок установки приведены в документации чарта.
