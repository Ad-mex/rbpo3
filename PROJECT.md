# PROJECT.md — паспорт проекта

## Общие сведения
Команда rbpo3. Продукт: Market simulation (order + payment service).
Участники: M1 — Ad-mex, M2 — dfdigger.
Стек: Python 3.13, FastAPI, SQLAlchemy 2 (async), asyncpg, aio-pika, PostgreSQL 16, RabbitMQ 3.13, Docker Compose.

## Раздел 1. Назначение
Продукт принимает заказы и проводит оплату через отдельный платёжный сервис. Пользователь создаёт заказ, payment_service списывает сумму со счёта, статус заказа обновляется (завершён или отменён). Система разделена на два сервиса, которые общаются через RabbitMQ по паттерну transactional outbox/inbox. Это даёт устойчивость к падению сервиса и к повторной доставке сообщений.

## Раздел 2. Граница продукта
Входит: HTTP API order_service и payment_service, четыре фоновых воркера (order_outbox_relay, order_consumer, payment_outbox_relay, payment_consumer), две базы PostgreSQL, очереди RabbitMQ order.payment и order.status с DLQ, HMAC-контракт X-User-Secret → user_id.
Внешнее, но используется: RabbitMQ, PostgreSQL, pgAdmin (инструмент разработчика, не входит в границу продукта).
Сознательно не реализуем: полноценную аутентификацию с паролем/токеном, ротацию USER_ID_PEPPER, Web UI, активный DAST, собственные Dockerfile.

## Раздел 3. Пользователи и действия
| Роль | Кто это | Что может | Что недоступно |
|---|---|---|---|
| Пользователь (клиент API) | Любой с X-User-Secret ≥16 символов | Создать заказ, создать счёт, пополнить счёт, читать /docs и /openapi.json | Видеть чужие заказы, действовать от имени другого user_id, менять статус заказа напрямую, читать БД через API |
| Оператор стенда | Тот, кто запускает docker compose up | Поднять/остановить контейнеры, читать логи, подключаться к PostgreSQL и RabbitMQ напрямую, просматривать pgAdmin | Влиять на бизнес-логику через API без X-User-Secret |
| Разработчик | Член команды | Всё, что оператор, плюс менять код, пересобирать контейнеры, менять .env | — |

Клиент API не может действовать от имени другого пользователя (F-01, HMAC-контракт). Оператор имеет прямой доступ к БД, но это административный доступ, не через API.

## Раздел 4. Сквозные сценарии

Сценарий 1: успешная оплата. У клиента есть X-User-Secret и достаточный баланс. POST /orders → order_service пишет заказ и outbox order.created → order_outbox_relay публикует в order.payment → payment_consumer списывает сумму, пишет inbox и outbox order.payment_success → payment_outbox_relay публикует в order.status → order_consumer ставит статус FINISHED. Меняются: orders (status, updated_at) и outbox_events в order_db; accounts (balance), inbox_events, outbox_events в payment_db.

Сценарий 2: отмена из-за нехватки средств. Шаги 1–3 как выше. payment_consumer видит balance < amount, пишет outbox order.payment_fail с причиной, средства не списывает. order_consumer ставит CANCELLED. Баланс не меняется.

Сценарий 3: битое сообщение. В order.payment попало сообщение с невалидным JSON или без обязательного поля. consumer ловит исключение, reject(requeue=False), RabbitMQ отправляет в order.payment.dlq. Рабочая очередь не блокируется. Подтверждено scripts/minimal_dlq.sh и scripts/check_dlq_fields.sh.

## Раздел 5. Значимые данные
Класс 1: заказы (orders в order_db). id, user_id, amount, description, status, created_at, updated_at. Раскрытие даёт просмотр чужих заказов. Неправильное изменение искажает финансовую картину и бизнес-логику. Удаление теряет историю. Недоступность блокирует создание заказов.
Класс 2: счета (accounts в payment_db). user_id, balance, currency. Раскрытие даёт просмотр чужих балансов. Подмена balance позволяет оплатить без средств. Удаление теряет счёт. Недоступность блокирует оплату.
Класс 3: USER_ID_PEPPER (секрет). Серверный секрет, из которого выводятся user_id. Раскрытие позволяет действовать от имени любого пользователя. Ротация инвалидирует все user_id. Удаление ломает API.
Класс 4: сообщения RabbitMQ. order.created, order.payment_success, order.payment_fail, их DLQ. Подмена меняет статус заказа или баланс. Удаление теряет событие. Недоступность останавливает конвейер.

## Раздел 6. Компоненты и взаимодействия
Клиент → order_api и payment_api: HTTP, JSON, X-User-Secret.
order_api → order_postgres, payment_api → payment_postgres: SQL через asyncpg.
order_outbox_relay → RabbitMQ: publish в exchange orders, routing key order.created.
payment_outbox_relay → RabbitMQ: publish с routing key order.payment_success или order.payment_fail.
payment_consumer ← RabbitMQ: consume из order.payment, пишет в payment_postgres.
order_consumer ← RabbitMQ: consume из order.status, пишет в order_postgres.
pgAdmin → PostgreSQL: TCP, только для разработчика.

## Раздел 7. Источники данных
HTTP JSON: POST /orders (amount > 0, description 1–500), POST /payments/create_account (currency 1–10), POST /payments/deposit_account (amount > 0).
HTTP-заголовок X-User-Secret (≥16 символов).
RabbitMQ order.created: order_id, user_id, amount, description, created_at, event_type.
RabbitMQ order.payment_success / order.payment_fail: payment_result, order_id, user_id, amount, description, created_at, event_type, reason (только для fail).
Файлы: .env (секреты, не коммитится), .env.example, requirements.txt, docker-compose.yml.
Внешних API нет.

## Раздел 8. Минимальное функциональное ядро
Обязательные функции: POST /orders, POST /payments/create_account, POST /payments/deposit_account, order_outbox_relay, payment_consumer, payment_outbox_relay, order_consumer, HMAC-контракт X-User-Secret → user_id, DLQ для обоих consumer'ов.
Можно исключить: pgAdmin, метрики и мониторинг, UI, полноценную аутентификацию, ротацию pepper.

## Раздел 9. Стек и путь к первой версии
Стек: Python 3.13, FastAPI 0.136.0, Starlette 1.3.1, Pydantic 2.13.3, SQLAlchemy 2.0.49 (async), asyncpg 0.31.0, aio-pika 9.6.2, PostgreSQL 16, RabbitMQ 3.13, Docker Compose.
Путь: 1) PostgreSQL и RabbitMQ в compose, 2) order_service (создание заказа, outbox, relay), 3) payment_service (счёт, оплата, inbox, outbox, relay), 4) связка через очереди order.payment и order.status, 5) HMAC-контракт X-User-Secret, 6) закрытие F-01 (auth), F-02 (невалидный JSON в DLQ), F-03 (field-level JSON в DLQ).

## Раздел 10. Локальный запуск
Требования: Docker Engine 20.10+ и Compose v2, Python 3.13 для инструментов проверки на хосте, pipx для pip-audit и cyclonedx-bom, свободные порты 8001, 8002, 5433, 5434, 5672, 15672, 5050.

Установка и запуск:
1. git clone URL && cd repo
2. cp .env.example .env, заполнить RABBITMQ_PASS, ORDER_PG_PASS, PAYMENT_PG_PASS, PGADMIN_PASS, USER_ID_PEPPER (openssl rand -hex 32)
3. docker compose up -d
4. docker compose ps (все контейнеры healthy/running)

Проверка:
curl -s http://localhost:8001/ и curl -s http://localhost:8002/
./scripts/check_auth.sh
./scripts/minimal_dlq.sh
./scripts/check_dlq_fields.sh

Ожидаемый результат: curl возвращает {"service": "ok", "name": ...}, check_auth.sh → [PASS] Auth contract enforced, minimal_dlq.sh → [PASS] DLQ works for both consumers, check_dlq_fields.sh → [PASS] F-03 fixed.

Остановка: docker compose down (или с -v для сброса БД).

Переменные .env: RABBITMQ_USER, RABBITMQ_PASS (RabbitMQ), PG_USER, ORDER_PG_PASS, PAYMENT_PG_PASS (PostgreSQL), PGADMIN_EMAIL, PGADMIN_PASS (pgAdmin), USER_ID_PEPPER (HMAC). .env в .gitignore, в репозитории только .env.example.