# Запуск Sparkly MCP

MCP читает парки, устройства, проблемы и сборки из PostgreSQL, а логи, метрики, запуски и падения из ClickHouse. Транспорт — Streamable HTTP. Backend выдаёт токены и публикует публичные ключи, но не участвует в чтении данных. См. [план](PLAN.md).

## Выпустить токен

Вызовите `ParkService/IssueMcpToken` через Envoy с действующей пользовательской сессией и UUID парка. Например, если сессия уже сохранена в `session.cookies`:

```sh
curl --fail-with-body --cookie session.cookies \
  -H 'Content-Type: application/json' \
  -H 'Connect-Protocol-Version: 1' \
  --data "{\"parkId\":\"$PARK_ID\"}" \
  "$SPARKLY_URL/sparkly.backend.v1.ParkService/IssueMcpToken"
```

Для локального Compose `SPARKLY_URL=http://127.0.0.1:10000`. Не обращайтесь к порту Backend напрямую: пользовательскую сессию проверяет Envoy. Backend выдаёт `accessToken` и `expiresAt` только участникам парка. Токен действует 30 минут, подходит только для MCP и одного парка. Передайте `accessToken` клиенту как Bearer-токен. Не записывайте его в Git или логи.

Файл токенов на сервере не нужен. Когда токен истечёт, запросите новый; перезапуск MCP не требуется. Удаление пользователя из парка применяется на следующем вызове. Индивидуального отзыва JWT до истечения срока нет.

## Подключить OMP

В локальной пользовательской конфигурации `~/.omp/agent/mcp.json` задайте:

```json
{
  "mcpServers": {
    "sparkly": {
      "type": "http",
      "url": "https://sparkly.run/mcp",
      "headers": {
        "Authorization": "Bearer <выданный токен>"
      }
    }
  }
}
```

Выполните `/mcp reload` и `/mcp test sparkly`. Для MCP Inspector выберите Streamable HTTP и тот же заголовок; у `get_park_context` нет аргументов. OAuth и `/mcp reauth` не используются. Для прямого локального запуска URL — `http://127.0.0.1:8083/mcp`, для Compose через Envoy — `http://127.0.0.1:10000/mcp`.

## Найти логи

Аргументы `search_logs`:

```json
{
  "device_id": "00000000-0000-0000-0000-000000000001",
  "from_time": "2026-01-02T12:00:00Z",
  "to_time": "2026-01-02T12:15:00Z",
  "levels": ["WARN", "ERROR"],
  "query": "sensor",
  "limit": 25
}
```

Окно UTC `[from_time,to_time)` — не больше двух часов. Поиск по `query` буквальный и учитывает регистр. При наличии `next_cursor` передайте его в `cursor` с теми же фильтрами и `limit`; срок действия курсора — 10 минут. MCP перепроверяет членство в парке на каждой странице. Весь ответ ≤16 КиБ, текст одной строки ≤768 байт. `truncated` означает обрезанный текст или срабатывание бюджета страницы, а не конец выдачи. Для недекодированного defmt `message` остаётся `null`; ищем только по сохранённому тексту, не по hex.

## Посмотреть метрики и события

- `query_device_metrics`: передайте `device_id`, `from_time`, `to_time`, `metric_ids` (1–3 идентификатора `uint64`, большие ID можно передать строкой) и `step_minutes` (1, 5, 15 или 60). Окно UTC `[from_time,to_time)` — не больше 24 часов и 120 интервалов. В `series` входят только серии с измерениями. Начало интервала — `bucket_origin + bucket_index × step_minutes`. Строки `gauge`: `[bucket_index, min, max, avg, sample_count]`; строки `counter_delta`: `[bucket_index, sum, sample_count]`. Сумма передаётся десятичной строкой без округления. Отсутствующие интервалы не заполняются нулями. Если ответ больше 24 КиБ, сократите окно или увеличьте шаг; частичный агрегат не возвращается.
- `list_device_events`: передайте `device_id`, `from_time`, `to_time` (UTC, до 7 суток), опционально `kind` (`boot`/`crash`), `limit` (1–30, по умолчанию 20) и `cursor`. События идут от новых к старым; для следующей страницы сохраняйте фильтры и `limit`. Ответ ограничен 12 КиБ.
- `get_crash`: передайте `crash_ref` из события `crash`. Ссылка действует 10 минут для того же пользователя и парка. Ответ содержит причину, сборку и до 24 кадров с адресом, функцией, файлом и строкой (неизвестные символы — `null`). Сырой стек и регистры недоступны. Если кадры или поля обрезаны по лимиту 8 КиБ, `truncated` равен `true`.

## Посмотреть метаданные

- `get_park_context` возвращает ID, название и описание парка из токена.
- `get_device_context`: передайте `device_id`. Ответ содержит имя устройства, время регистрации, записанную сборку (если есть) и не более 20 групп. Токен устройства и ключи артефактов не выдаются. Ответ ограничен 4 КиБ.
- `list_issues`: передайте `from_time`, `to_time`, необязательные `severity` (`info`, `low`, `medium`, `high`, `critical`) и `is_resolved` (`true`/`false`). Выдача отсортирована от новых к старым по `last_at`. Ответ ограничен 12 КиБ.
- `get_issue`: передайте `issue_id`. Ответ содержит заголовок, важность, статус, даты и описание (до 2 КиБ текста, весь ответ до 4 КиБ).
- `list_firmware_versions`: передайте `from_time` и `to_time`. Выдача отсортирована от новых к старым по `created_at` сборки. В неё входят коммит и связанный релиз, если он есть. Это каталог, не история развёртываний. Ответ ограничен 8 КиБ.

Для обоих списков окно UTC `[from_time,to_time)` не превышает 30 суток, `limit` от 1 до 30 (по умолчанию 20). Для следующей страницы передайте `next_cursor` как `cursor` с тем же окном, фильтрами и `limit`. Курсор действует 10 минут. Пустой список возвращается без ошибки, а чужое или отсутствующее устройство и проблема дают одинаковый `NOT_FOUND`.

## Подготовить PostgreSQL

Сначала примените штатную схему Sparkly при запуске backend. Для `MCP_POSTGRES_DSN` используйте обычную роль приложения в этой базе: отдельная роль или SQL-скрипт для MCP не нужны. Подключения MCP работают в режиме read-only, не меняющем права той же роли в других приложениях.

## Подготовить ClickHouse

Запустите Analytics, чтобы применить штатные миграции. MCP читает существующие таблицы `logs`, `metrics`, `boots` и `crashes` напрямую, с дедупликацией через `FINAL`. Представления, профили и миграции специально для MCP не нужны.

Для MCP используйте отдельную учётную запись с `SELECT` только на нужные столбцы. Например, для базы `sparkly`:

```sql
CREATE USER sparkly_mcp_login IDENTIFIED WITH sha256_password BY '<пароль>' SETTINGS readonly = 2;
GRANT SELECT (park_id, device_id, batch_id, event_index, received_at, level, module, message,
              truncated, defmt_raw_hex, diagnostics) ON sparkly.logs TO sparkly_mcp_login;
GRANT SELECT (park_id, device_id, received_at, metric_id, kind, value, counter_delta)
    ON sparkly.metrics TO sparkly_mcp_login;
GRANT SELECT (park_id, device_id, batch_id, event_index, received_at, boot_id, build_id,
              reset_reason, firmware_version) ON sparkly.boots TO sparkly_mcp_login;
GRANT SELECT (park_id, device_id, batch_id, event_index, received_at, boot_id, build_id,
              reason, frames) ON sparkly.crashes TO sparkly_mcp_login;
```

`readonly = 2` запрещает запись, но позволяет MCP задавать лимиты для отдельных запросов. MCP использует `defmt_raw_hex` только для определения статуса декодирования; сырой defmt, стеки и регистры в ответах не выдаёт.

MCP задаёт для каждого запроса пределы: 2 секунды, 1 млн строк, 64 МиБ чтения и 128 МиБ памяти; одновременно выполняется не более четырёх запросов сервиса на процесс. При превышении лимита возвращается ошибка, а не частичный результат.

## Запустить

| Переменная | Значение |
|---|---|
| `MCP_POSTGRES_DSN` | URI штатной роли приложения PostgreSQL. Используйте `sslmode=verify-full` с доверенным CA на сервере. |
| `MCP_CLICKHOUSE_DSN` | HTTP(S) URI отдельного пользователя с базой в пути, например `https://sparkly_mcp_login:<пароль>@clickhouse:8443/sparkly`. Кодируйте спецсимволы URI; для production используйте TLS и доверенный CA. |
| `MCP_CURSOR_KEY` | Отдельный случайный 32-байтный ключ в hex (`openssl rand -hex 32`). Один ключ на все реплики; замена делает ранее выданные курсоры недействительными. |
| `MCP_JWKS_URL` | Доверенный HTTP(S) URL `/.well-known/jwks.json`. Для доступа через внешнюю сеть используйте HTTPS. Публичные ключи кэшируются на 5 минут; неизвестный `kid` вызывает обновление с ограничением частоты при промахах. Если подходящих ключей в действующем кэше нет и JWKS недоступен, MCP отвечает `503`. |
| `MCP_HOST`, `MCP_PORT` | Bind по умолчанию `127.0.0.1:8083`. |
| `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS` | Точные списки через запятую. Укажите допустимые Host (с портом при его наличии) при нелокальном bind. Если браузерный клиент отправляет `Origin`, внесите его точный origin. |

- **Локально:** задайте обе DSN, `MCP_CURSOR_KEY` и `MCP_JWKS_URL`, затем `uv run --project mcp --locked sparkly-mcp`.
- **Compose:** задайте DSN и ключ курсоров. При работающем Backend запустите `docker compose --profile mcp up -d postgres clickhouse envoy mcp`. MCP получает ключи через `http://envoy:10000/.well-known/jwks.json` по умолчанию, свой порт не публикует. Для другого адреса прокси задайте `MCP_ALLOWED_HOSTS`.
- **Helm:** включите `components.mcp.enabled=true`. В namespace релиза создайте Secret `sparkly-mcp` с ключами `postgres-dsn`, `clickhouse-dsn` и `cursor-key`. Имя секрета настраивается в `mcp.secretName`. Если подписывающий Backend развёрнут отдельно, задайте доверенный HTTPS URL в `mcp.jwksURL`. Используйте HTTPS на ingress и разрешите MCP доступ к обеим БД.

## Проверки

`pnpm nx run mcp:check` выполняет Ruff и Python-тесты. Для интеграции задайте `MCP_TEST_POSTGRES_DSN` и `MCP_TEST_CLICKHOUSE_DSN` для отдельных PostgreSQL 18 и ClickHouse 26.8 с правами создавать базы и тестовые учётные записи. Тесты создают временную базу PostgreSQL со штатной ролью приложения и применяют только штатную схему Analytics в отдельной базе ClickHouse. Не указывайте production. CI поднимает обе БД автоматически.
