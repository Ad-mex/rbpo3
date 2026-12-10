# Индекс свидетельств (Evidence Index)

Сводная таблица ключевых цепочек: какое свойство подтверждаем, какие
связи с T/SR/D, какие фактические свидетельства на рассматриваемом
кандидате, что доказано и что осталось за границей проверки.

---

## Рассматриваемый кандидат

- **Версия:** commit `be85db381ef65ad31444473e853bdb4683b5decd`
  (HEAD -> main, «DAST zap»). Рабочее дерево по отслеживаемым файлам
  чистое.
- **Образ/сборка:** образы не собираются из Dockerfile. Контейнеры
  поднимаются из базовых образов `python:3.13-slim`, `postgres:16`,
  `rabbitmq:3-management`, `dpage/pgadmin4:8` через docker-compose.yml.
  Код монтируется volume'ом `./:/app`, зависимости ставятся `pip install
  -r requirements.txt` при старте контейнера.
- **Стенд и граница проверки:** локальный docker-compose проект `rbpo3`,
  сеть `rbpo3_default`. Все проверки выполнялись на этом стенде.
  Внешние сервисы не использовались.
- **Сводный реестр:** `findings-register.md`.
- **Решение о выпуске:** `release-decision.md`.

---

## Ключевые цепочки

| ID | Какое свойство подтверждаем, связи с T/SR/D | Фактическое свидетельство для кандидата | Вывод, ограничение или разрыв |
|---|---|---|---|
| E-01 | Auth-контракт: сервер сам выводит user_id из X-User-Secret, не доверяет телу запроса. F-01. | `scripts/check_auth.sh` + `artifacts/artifact_auth.after`, коммит `c9e988c`. Негативная: без заголовка 401, короткий secret 400. Позитивная: валидный secret 201, user_id в ответе отсутствует. | Подтверждено на публичных тестах. HMAC-контракт не полноценная аутентификация, secret не ротируется. |
| E-02 | Устойчивость consumer'ов к невалидному JSON: сообщение уходит в DLQ, очередь не блокируется. F-02. | `scripts/minimal_dlq.sh` + `artifacts/artifact_minimal_dlq.after`, коммит `94441d7`. rmq=0/0 на рабочей очереди, rmq=1/0 в DLQ для обоих consumer'ов. | Подтверждено для синтаксически битого JSON. Семантически неверные поля (несуществующий order_id) не покрыты этим тестом. |
| E-03 | Устойчивость payment consumer к field-level malformed JSON: нет KeyError, нет Decimal error, сообщение в DLQ. F-03. | `scripts/check_dlq_fields.sh` + `artifacts/artifact_dlq_fields.after`, коммит `5344893`. Оба кейса (без user_id, amount=not-a-number) дают DLQ=1/0, рабочая очередь 0/0. | Подтверждено для payment consumer. Аналогичный field-level кейс для order consumer отдельно не проверялся. |
| E-04 | Секреты убраны из отслеживаемых файлов. F-04, F-05. | `artifacts/composelint_log.json` (до, коммит `af43e1a`), `artifacts/composelint_after.json` (после, коммит `708c154`). CL-0020 и CL-0021 исчезли. `git grep USER_ID_PEPPER` по отслеживаемым файлам пуст. | Подтверждено для docker-compose.yml. `.env` не коммитится, но и не защищён техническими мерами (организационная мера). |
| E-05 | Python-зависимости без известных блокирующих уязвимостей. F-06. | `artifacts/pip_audit_log.json` (до, коммит `708c154`): 4 пакета с CVE. После `pip-audit --fix` повторный прогон дал `No known vulnerabilities found` (коммит `542c7bc`). Контейнеры запускаются. | Подтверждено для Python-зависимостей из requirements.txt. Функциональный регресс после обновления не прогонялся, только запуск контейнеров. |
| E-06 | Состав Python-зависимостей зафиксирован. F-06, AVC-04. | `artifacts/sbom_log.json`, коммит `24d9e20`. 28 компонентов, purl, версии совпадают с `requirements.txt` после `pip-audit --fix`. | Подтверждено как инвентаризация. Не является отчётом об уязвимостях. Граф транзитивных зависимостей не построен. |
| E-07 | Статический анализ Python-кода не выявил известных небезопасных паттернов. AVC-01. | `artifacts/bandit_log.json`, коммит `af43e1a`. `results: []`, `errors: []`, loc=1454. | Подтверждено для области `src/`. Ноль находок не означает «код безопасен», означает «в области сигналов плагинов Bandit нет». |
| E-08 | Системные пакеты базовых образов: CVE зафиксированы, применимость оценена. F-07. | `artifacts/trivy/*.json`, `*.txt`, `*.fixed.json`, коммит `2155816`. 9 + 56 + 78 + 107 HIGH/CRITICAL по четырём образам. | Подтверждено как инвентаризация. Реальная достижимость почти всех CVE нулевая (ОС-слой, не код проекта). Принято вне границы контроля. |
| E-09 | Публичная поверхность API не содержит High/Medium находок по пассивному DAST. F-08. | `artifacts/zap/order_api_baseline.json`, `artifacts/zap/payment_api_baseline.json`, коммит `be85db3`. Только Low и Informational: CORP missing, X-Content-Type-Options missing, Storable and Cacheable Content. | Подтверждено для публичных эндпоинтов (`/`, `/docs`, `/openapi.json`). Аутентифицированные эндпоинты (`/orders`, `/payments/*`) не покрыты: baseline не подставляет X-User-Secret. |

---

## Пробелы

- **Аутентифицированные эндпоинты в DAST.** ZAP Baseline покрыл только
  публичную часть (`/`, `/docs`, `/openapi.json`). Бизнес-логика
  `/orders`, `/payments/create_account`, `/payments/deposit_account` не
  проверялась динамическим сканером. Это задокументировано в AVC-06 и
  F-08. Закрывается настройкой context-файла ZAP с X-User-Secret в
  заголовке.
- **Функциональный регресс после обновления зависимостей.** После
  `pip-audit --fix` (F-06) прогонялся только запуск контейнеров.
  Полный прогон всех сценариев не делался. Риск: обновление Starlette
  с 1.0.0 до 1.3.1 могло изменить поведение в местах, которые тесты не
  покрывают.
- **Field-level malformed JSON в order consumer.** F-03 покрывает
  payment consumer. Симметричный кейс для order consumer (сообщение
  в order.status без обязательного поля) отдельным скриптом не
  проверялся, хотя try/except там есть в том же коммите `5344893`.
- **Семантически неверные сообщения.** Ни `minimal_dlq.sh`, ни
  `check_dlq_fields.sh` не проверяют, что происходит, если order_id
  валиден по форме, но заказа с таким id нет (OrderNotFoundError в
  `order_service` consumer). Этот путь в коде есть
  (`exceptions.OrderNotFoundError`), но теста на него нет.
- **Pin образов по digest.** В docker-compose.yml образы привязаны к
  тегам, не к digest (CL-0019 в AVC-02, F-07). Это принятый риск, но
  для воспроизводимости на защите важно, что именно запускалось: теги
  могут указывать на разные содержимые в разное время.

---

## Как повторить ключевые проверки

Из корня репозитория, при поднятом `docker compose up -d`:

```bash
# E-01: auth-контракт
./scripts/check_auth.sh

# E-02: DLQ для невалидного JSON
./scripts/minimal_dlq.sh

# E-03: DLQ для field-level malformed JSON
./scripts/check_dlq_fields.sh

# E-05: SCA
pipx run pip-audit -r requirements.txt

# E-06: SBOM
pipx run cyclonedx-bom requirements -i requirements.txt -o artifacts/sbom_log.json

# E-07: SAST
bandit -r src/ -f json -o artifacts/bandit_log.json

# E-04: секреты в compose
gitleaks dir . --no-banner --redact --report-format json \
  --report-path artifacts/gitleaks_log.json
compose-lint --format json docker-compose.yml > artifacts/composelint_log.json
git grep USER_ID_PEPPER  # ожидается пусто

# E-08: сканирование образов
./scripts/run_trivy.sh

# E-09: DAST (нужна сеть rbpo3_default)
docker run --rm --network rbpo3_default \
  -v $(pwd)/artifacts/zap:/zap/wrk/:rw \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t http://ms_order_api:8001 \
  -r order_api_baseline.html -J order_api_baseline.json -I