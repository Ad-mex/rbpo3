# Market simulation (MVP)

Microservice-style system: separate **FastAPI** apps, two **PostgreSQL** databases, **RabbitMQ** (topic exchange `orders`), **transactional outbox** for reliable publishing, and **inbox** records for consumed events. Background workers relay outbox rows to the broker and run consumers that drive order payment and status updates.

**Stack:** Python 3.13, FastAPI, SQLAlchemy 2 (async), asyncpg, aio-pika (RabbitMQ), PostgreSQL, Docker Compose (RabbitMQ management, pgAdmin, Postgres).

---

## Run

Repository root:

```bash
docker compose up -d
```

First start is slow: each app container runs `pip install -r requirements.txt` before the process. Stop: `docker compose down`. Drop DB volumes: `docker compose down -v`.

**Needs:** APIs plus all four workers for the full pipeline (outbox → queues → payment → back to order status). Restart one service after code edits: `docker compose restart <service_name>`.

---

## Use

| URL | Purpose |
|-----|---------|
| http://localhost:8001/docs | Order HTTP API |
| http://localhost:8002/docs | Payment HTTP API |
| http://localhost:15672 | RabbitMQ UI (`guest` / `guest`) |
| http://localhost:5050 | pgAdmin (`admin@example.com` / `admin`) |

**Flow:** In payment OpenAPI — create account for a `user_id`, deposit enough balance. In order OpenAPI — `POST /orders` with the same `user_id`, amount, description. Watch `orders` exchange and queues `order.payment` / `order.status` in RabbitMQ; inspect `orders`, `outbox_events`, `accounts` in pgAdmin (Postgres on host `localhost` **5433** / **5434**, or service hostnames `order_postgres` / `payment_postgres` port **5432** from inside Compose).

**Env:** `src/config.py` loads `src/.env` for `ORDER_DATABASE_URL`, `PAYMENT_DATABASE_URL`, `RABBIT_URL`. Compose sets these for containers; for running processes on the host, point URLs at `localhost` and the mapped ports above.
