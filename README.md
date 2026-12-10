# Market simulation: order + payment service

Два HTTP-сервиса на FastAPI, которые проводят заказ через оплату.
`order_service` принимает заказ и пишет событие `order.created` в outbox.
`payment_service` читает это событие, списывает сумму со счёта и публикует
результат (`order.payment_success` или `order.payment_fail`).
`order_service` обновляет статус заказа по результату оплаты.

Общение между сервисами идёт через RabbitMQ по паттерну transactional
outbox/inbox. Битые сообщения уходят в DLQ, очередь не блокируется.

Полное описание: [PROJECT.md](PROJECT.md). Требования безопасности и
модель угроз: [security.md](security.md).

## Стек

Python 3.13, FastAPI, Pydantic 2, SQLAlchemy 2 (async), asyncpg,
PostgreSQL 16 (две базы), aio-pika, RabbitMQ 3.13, Docker Compose.

## Как запустить

Требования: Docker Engine 20.10+, Docker Compose v2. Свободные порты
8001, 8002, 5433, 5434, 5672, 15672, 5050.

1. `git clone <URL> && cd <repo>`
2. `cp .env.example .env` и заполнить `RABBITMQ_PASS`, `ORDER_PG_PASS`,
   `PAYMENT_PG_PASS`, `PGADMIN_PASS`, `USER_ID_PEPPER`
   (последний: `openssl rand -hex 32`)
3. `docker compose up -d`
4. `docker compose ps` — все контейнеры healthy/running

Остановка: `docker compose down`. Сброс баз: `docker compose down -v`.

## Адреса

- order_api: http://localhost:8001, docs: /docs
- payment_api: http://localhost:8002, docs: /docs
- RabbitMQ management: http://localhost:15672
- pgAdmin: http://localhost:5050
- PostgreSQL: localhost:5433 (order_db), localhost:5434 (payment_db)

Логины и пароли для RabbitMQ и pgAdmin — из `.env`.

## Аутентификация

Эндпоинты, меняющие данные, требуют заголовок `X-User-Secret` длиной
не меньше 16 символов. `user_id` в теле запроса не принимается, сервер
выводит его сам:

    user_id = HMAC-SHA256(USER_ID_PEPPER, secret)[:16]

Без заголовка: 401. С заголовком короче 16 символов: 400.

## Маршруты

order_service (8001):

- `POST /orders` — создать заказ. Заголовок `X-User-Secret`, тело
  `{"amount": "10.00", "description": "..."}`. Ответ 201,
  `{"order_id": "...", "amount": "10.00", "description": "..."}`.
- `GET /` — health-check, `{"service": "ok", "name": "order_service"}`.
- `GET /docs`, `GET /openapi.json` — Swagger UI и схема.

payment_service (8002):

- `POST /payments/create_account` — создать счёт. Заголовок
  `X-User-Secret`, тело `{"currency": "USD"}`. Ответ 201,
  `{"balance": "0", "currency": "USD"}`.
- `POST /payments/deposit_account` — пополнить счёт. Заголовок
  `X-User-Secret`, тело `{"amount": "50.00"}`. Ответ 200,
  `{"balance": "50.00", "currency": "USD"}`.
- `GET /` — health-check, `{"service": "ok", "name": "payment_service"}`.
- `GET /docs`, `GET /openapi.json` — Swagger UI и схема.

`amount` больше 0, `description` 1–500 символов, `currency` 1–10
символов. `user_id` в ответах не возвращается.

## Сквозной сценарий

1. Создать счёт и пополнить его через payment_service.
2. Создать заказ через order_service с тем же `X-User-Secret`.
3. Дождаться, пока payment_service спишет сумму и order_service
   обновит статус заказа на `FINISHED` (успех) или `CANCELLED`
   (нехватка средств).

Примеры запросов — в Swagger UI (`/docs` обоих сервисов).

## Проверки

Скрипты в `scripts/`:

- `check_auth.sh` — auth-контракт: 401 без заголовка, 400 на короткий
  секрет, 201 на валидный, user_id в ответе отсутствует.
- `minimal_dlq.sh` — битый JSON уходит в DLQ, очередь не блокируется.
- `check_dlq_fields.sh` — сообщение без обязательного поля уходит
  в DLQ.
- `run_trivy.sh` — сканирование базовых образов через Trivy.

Ожидаемый результат: `[PASS]` в выводе каждого скрипта.

## Документация

- `PROJECT.md` — паспорт проекта, разделы 1–10.
- `security.md` — требования безопасности (SR), модель угроз (T),
  проектные решения (D), прослеживаемость.
- `findings-register.md` — реестр находок F-01…F-08.
- `evidence/avc-*.md` — автоматизированные проверки (Bandit, Gitleaks,
  compose-lint, pip-audit, SBOM, Trivy, ZAP).
- `evidence-index.md` — индекс ключевых цепочек E-01…E-09.
- `release-decision.md` — решение о выпуске, G-условия.
- `CONTRIBUTIONS.md` — вклад участников.
- `AI_USAGE.md` — декларация об использовании ИИ.