# Вклад участников

Фактические результаты.

---

## M1 — Ad-mex (adamkhr@yandex.ru)

Роль: тестировщик безопасности. Искал уязвимости, запускал
автоматизированные проверки, разбирал находки, исправлял код и
конфигурацию по результатам.

| Результат | Вклад | Проверяемый след |
|---|---|---|
| F-01: auth-контракт перестал доверять body.user_id | Нашёл дефект через `scripts/check_auth.sh` (3 из 5 проверок падали), спроектировал и реализовал HMAC-контракт X-User-Secret → user_id, убрал user_id из ответов API, перегенерировал проверки | Коммиты `1b5c791` (дефект), `c9e988c` (фикс), `6ce2561`, `5063038` (обновление тестов). Артефакты `artifacts/artifact_auth.log`, `artifacts/artifact_auth.after`. `findings-register.md` F-01 |
| F-02: невалидный JSON перестал вешать consumer'ов | Нашёл дефект через `scripts/minimal_dlq.sh` (rmq=1/1 unacked), добавил try/except вокруг парсинга и reject(requeue=False) в оба consumer'а, проверил повторно | Коммиты `3762185` (дефект), `94441d7` (фикс). Артефакты `artifacts/artifact_minimal_dlq.log`, `artifacts/artifact_minimal_dlq.after`. `findings-register.md` F-02 |
| F-03: field-level malformed JSON перестал вешать payment consumer | Нашёл дефект через `scripts/check_dlq_fields.sh` (rmq=1/1 unacked после фикса F-02), добавил try/except вокруг парсинга полей (UUID, Decimal, datetime) и reject в DLQ | Коммиты `699d634` (дефект), `5344893` (фикс). Артефакты `artifacts/artifact_dlq_fields.log`, `artifacts/artifact_dlq_fields.after`. `findings-register.md` F-03 |
| AVC-01: SAST (Bandit) | Запустил Bandit на `src/`, разобрал пустой результат, зафиксировал границы области (что Bandit не покрывает), оформил отчёт | `evidence/avc-01-bandit.md`, `artifacts/bandit_log.json`. Коммит `af43e1a` |
| AVC-02: поиск секретов (Gitleaks + compose-lint) | Запустил оба инструмента, обнаружил, что оба пропустили USER_ID_PEPPER по разным причинам, вынес все секреты из docker-compose.yml в .env, добавил .env.example, перегенерировал pepper, проверил повторно | `evidence/avc-02.md`, `artifacts/composelint_log.json`, `artifacts/composelint_after.json`. Коммит `708c154`. `findings-register.md` F-04, F-05 |
| AVC-03: SCA (pip-audit) | Запустил pip-audit, разобрал 9 CVE в 4 пакетах, обновил зависимости через --fix, пересобрал контейнеры, проверил повторно | `evidence/avc-03-audit.md`, `artifacts/pip_audit_log.json`. Коммит `542c7bc`. `findings-register.md` F-06 |
| AVC-04: SBOM (CycloneDX) | Сгенерировал SBOM по requirements.txt, проверил 28 компонентов, сверил версии с результатом pip-audit --fix, зафиксировал границы (нет графа зависимостей, нет системных пакетов) | `evidence/avc-04-sbom.md`, `artifacts/sbom_log.json`. Коммит `24d9e20` |
| AVC-05: сканирование образов (Trivy) | Написал `scripts/run_trivy.sh`, просканировал 4 базовых образа, разделил находки по применимости (ОС-слой, gosu, snakeoil, pgAdmin вне границы), оформил отчёт | `evidence/avc-05-trivy.md`, `artifacts/trivy/*.json`, `artifacts/trivy/*.txt`. Коммит `2155816`. `findings-register.md` F-07 |
| AVC-06: DAST (OWASP ZAP) | Запустил ZAP Baseline против order_api и payment_api в Docker-сети, разобрал алерты (все Low/Informational), зафиксировал пробел по аутентифицированным эндпоинтам | `evidence/avc-06-zap.md`, `artifacts/zap/order_api_baseline.json`, `artifacts/zap/payment_api_baseline.json`. Коммит `be85db3`. `findings-register.md` F-08 |
| security.md: SR, T, D | Сформулировал 7 требований безопасности с критериями приёмки, 9 угроз с приоритетным набором (T-01, T-04, T-05, T-06), 3 проектных решения с будущими проверками, построил таблицу прослеживаемости | `security.md` |
| findings-register.md | Свёл все находки F-01…F-08 в единый реестр с источником, применимостью, решением и свидетельствами | `findings-register.md` |
| evidence-index.md | Свёл ключевые цепочки E-01…E-09, перечислил пробелы, команды воспроизведения, условия пересмотра | `evidence-index.md` |
| release-decision.md | Сформулировал 11 G-условий с привязкой к SR/T/D, зафиксировал закрытые и открытые проблемы, принял решение о выпуске с остаточными рисками, описал условия пересмотра | `release-decision.md` |
| PROJECT.md | Собрал паспорт проекта (разделы 1–10), включая границу продукта, пользователей, сценарии, значимые данные, источники данных, ядро, стек, локальный запуск | `PROJECT.md` |

---

## M2 — dfdigger (denisshcherbakov645@gmail.com)

Роль: разработчик, написал изначальный код продукта. На коде `c1dc166`
подтвердил свойства E-01…E-03 и повторно прогнал SAST.

| Результат | Вклад | Проверяемый след |
|---|---|---|
| Изначальный код продукта | Написал order_service и payment_service: HTTP API, SQLAlchemy-модели, репозитории, транзакционный outbox, inbox, consumer'ы, outbox_relay, publisher, docker-compose.yml, requirements.txt | Коммиты `712dcfe` (Initial commit), `adb71e6` (fix readme). Вся директория `src/`, `docker-compose.yml`, `requirements.txt` |
| Базовая структура docker-compose | Поднял RabbitMQ, две PostgreSQL, pgAdmin, четыре воркера, два API, healthcheck'и, volumes | `docker-compose.yml`, коммит `712dcfe` |
| Подтверждение E-01…E-03 на коде `c1dc166` | На дереве `c1dc166` при поднятом compose прогнал `scripts/check_auth.sh`, `scripts/minimal_dlq.sh` и `scripts/check_dlq_fields.sh`. Все три PASS. Без `X-User-Secret` — 401, короткий секрет — 400, валидный секрет принимается и `user_id` в ответе нет. Битый JSON уходит в DLQ обоих consumer'ов (рабочие очереди `rmq=0/0`, DLQ `rmq=1/0`). Field-level malformed (нет `user_id`, `amount=not-a-number`) у payment consumer тоже уходит в `order.payment.dlq`. Код сервисов с `be85db3` не менялся, прежние свидетельства E-01…E-03 на этом дереве применимы. | `artifacts/m2_check_auth.log`, `artifacts/m2_minimal_dlq.log`, `artifacts/m2_dlq_fields.log`. Код: `c1dc166` |
| AVC-01 повторно: SAST (Bandit) на коде `c1dc166` | Повторно запустил Bandit по `src/`. `results: []`, `errors: []`, loc=1454, nosec=0 — тот же пустой результат, что в `artifacts/bandit_log.json`. Пустой отчёт значит, что плагины Bandit в `src/` ничего не пометили. Он не смотрит shell-скрипты, compose и секреты и не подтверждает auth или DLQ. | `artifacts/m2_bandit.json`. Код: `c1dc166`. Первый прогон: `artifacts/bandit_log.json`, коммит `af43e1a` |

---

## Совместные результаты

| Результат | Вклад M1 | Вклад M2 | Проверяемый след |
|---|---|---|---|
| Работоспособное функциональное ядро и свойства E-01…E-03 | Нашёл и закрыл F-01, F-02, F-03 (auth, DLQ), сохранил первые прогоны скриптов | Написал изначальный код order_service и payment_service. На коде `c1dc166` повторно прогнал `check_auth.sh`, `minimal_dlq.sh` и `check_dlq_fields.sh`: все три PASS, свойства на этом дереве держатся | Коммиты `c9e988c`, `94441d7`, `5344893` (M1) и `712dcfe` (M2). Повтор M2: `artifacts/m2_check_auth.log`, `artifacts/m2_minimal_dlq.log`, `artifacts/m2_dlq_fields.log`, код `c1dc166` |
| Секреты убраны из репозитория | Нашёл утечку (F-04, F-05), вынес в .env, перегенерировал pepper | Написал docker-compose.yml, в котором секреты были захардкожены | Коммит `708c154` (M1) и `712dcfe` (M2) |
| SAST по `src/` без находок Bandit | Первый прогон Bandit, разбор пустого результата и границ области | Повторный прогон на коде `c1dc166`: `results` и `errors` пустые, loc=1454, вывод совпал с первым | `artifacts/bandit_log.json`, коммит `af43e1a` (M1). `artifacts/m2_bandit.json`, код `c1dc166` (M2) |
