# Реестр находок и решений (Findings & Decisions Register)

Одна запись = одна причина, даже если её заметили несколько инструментов.
Для каждой записи: источник, применимость, решение, свидетельства.
Ссылки на AVC-* ведут в evidence/, артефакты — в artifacts/.

Нумерация:
- F-01..F-03 — реальные дефекты, найденные и исправленные в ходе разработки.
- F-04..F-08 — находки автоматизированных проверок.
- Bandit и SBOM — отдельным разделом «Проверки без находок».

---

## F-01: Auth-контракт доверял body.user_id

**Источник и версия объекта:** scripts/check_auth.sh, коммит
1b5c7919581a77732c7ecd56b284bf4f90b0fe13 («No auth now»).

**Указатель:** scripts/check_auth.sh, «Test 1: POST /orders, X-User-Id(A)
!= body.user_id(B)».

**Заявленный риск:** клиент мог создать заказ или пополнить счёт от имени
произвольного user_id, потому что API читал user_id из тела запроса без
проверки. Нарушена целостность авторства операций.

**Применимость и достижимость:** воспроизведено, 3 из 5 проверок падали:
POST /orders accepted (201) с mismatched user_id, POST /orders accepted
(201) без X-User-Id, POST /payments/deposit_account accepted (200) с
mismatched user_id.

**Статус анализа:** подтверждён.

**Обоснование и приоритет:** High. Любой клиент мог действовать от имени
другого пользователя. Не требует особых условий — достаточно подставить
user_id в тело.

**Решение и состояние:** исправлено. Введён контракт X-User-Secret +
HMAC(USER_ID_PEPPER, secret) -> user_id. user_id больше не читается из
тела, вычисляется на сервере. Из ответов API убран user_id.
Коммит c9e988c0041e99577035640a97dd07bf1ebb2ccf («New id mechanism»).

**Ответственный и следующий шаг:** закрыто. Пересмотр при смене модели
аутентификации.

**Свидетельства:** artifacts/artifact_auth.log (до, VULNERABLE),
artifacts/artifact_auth.after (после, PASS), scripts/check_auth.sh.

**Остаток и пересмотр:** HMAC-контракт не заменяет полноценную
аутентификацию, secret не ротируется. Пересмотр при добавлении
password/token.

---

## F-02: Невалидный JSON вешал consumer'ов

**Источник и версия объекта:** scripts/minimal_dlq.sh, коммит
3762185e1d0d07ea768f67d65846f009d757febd («Found dlq problem»).

**Указатель:** scripts/minimal_dlq.sh, «publish not-a-json -> order.created»
и «publish not-a-json -> order.payment_success».

**Заявленный риск:** consumer парсил body и падал на json.loads без reject.
Сообщение оставалось unacked, висело в очереди, DLQ не получал ничего.
Один битый пакет блокировал всю очередь.

**Применимость и достижимость:** воспроизведено на обоих consumer'ах
(order и payment). rmq=1/1 unacked после 30 секунд, DLQ пуст.

**Статус анализа:** подтверждён.

**Обоснование и приоритет:** High. Достаточно одного битого сообщения от
любого источника, чтобы consumer перестал обрабатывать очередь. DoS на
весь конвейер.

**Решение и состояние:** исправлено. Добавлен try/except вокруг
json.loads и парсинга полей, при ошибке message.reject(requeue=False),
сообщение уходит в DLQ.
Коммит 94441d725d61ebfe1396528f9be24a14f168d299 («Fixed dlq problem»).

**Ответственный и следующий шаг:** закрыто.

**Свидетельства:** artifacts/artifact_minimal_dlq.log (до, FAIL),
artifacts/artifact_minimal_dlq.after (после, PASS),
scripts/minimal_dlq.sh.

**Остаток и пересмотр:** покрывает невалидный JSON и отсутствующие поля.
Не покрывает семантически неверные поля (например, order_id не UUID
существующего заказа) — для этого отдельный reject в process_event.

---

## F-03: Сообщения с валидным JSON, но без нужных полей, вешали payment consumer

**Источник и версия объекта:** scripts/check_dlq_fields.sh, коммит
699d634dfbfd7d9a69f892bfae2ddd1783e1d653 («Found another dlq problem»).

**Указатель:** scripts/check_dlq_fields.sh, «Test 1: {order_id} only
(no user_id)» и «Test 2: {order_id, user_id, amount=not-a-number}».

**Заявленный риск:** после исправления F-02 payment consumer парсил JSON,
но падал на body["user_id"] или Decimal(body["amount"]), и сообщение
снова висело unacked. То есть F-02 закрыл синтаксические ошибки, но не
field-level.

**Применимость и достижимость:** воспроизведено. order.payment not empty
after 30s: rmq=1/1. DLQ пуст.

**Статус анализа:** подтверждён.

**Обоснование и приоритет:** High. Тот же эффект, что F-02, но на другой
стадии парсинга. Пропущенный кейс после первого фикса.

**Решение и состояние:** исправлено. try/except вокруг парсинга полей
(UUID, Decimal, datetime), reject(requeue=False) в DLQ.
Коммит 5344893585822300950f58d236b204e9880cee0d
(«Fixed another dlq problem»).

**Ответственный и следующий шаг:** закрыто.

**Свидетельства:** artifacts/artifact_dlq_fields.log (до, FAIL),
artifacts/artifact_dlq_fields.after (после, PASS),
scripts/check_dlq_fields.sh.

**Остаток и пересмотр:** order_service consumer тоже имеет try/except
(закрыт в том же коммите), но field-level кейс для order_service
отдельно не проверялся. Пересмотр при добавлении новых полей в payload.

---

## F-04: Секреты в docker-compose.yml

**Источник и версия объекта:** compose-lint 1.11.0, artifacts/composelint_log.json,
коммит af43e1a74a3c562cd27db7f649eec1fc6fa42e24 (AVC-01, состояние
docker-compose.yml до фикса).

**Указатель:** CL-0020 (high) — RABBITMQ_DEFAULT_PASS, POSTGRES_PASSWORD x2,
PGADMIN_DEFAULT_PASSWORD с литеральными значениями. CL-0021 (high) —
inline credential в URL ORDER_DATABASE_URL, PAYMENT_DATABASE_URL,
RABBIT_URL для 6 python-сервисов.

**Заявленный риск:** секреты видны через docker inspect, /proc/<pid>/environ,
docker compose config, логи CI. Любой с доступом к daemon читает пароли
БД и RabbitMQ.

**Применимость и достижимость:** применимо, это работающая конфигурация.

**Статус анализа:** подтверждён.

**Обоснование и приоритет:** High. Прямая утечка credentials.

**Решение и состояние:** исправлено. Все секреты вынесены в .env (в
.gitignore), в docker-compose.yml остались только ${VAR}. Добавлен
.env.example с плейсхолдерами. Повторный compose-lint: CL-0020/CL-0021
больше не срабатывают. Коммит 708c1549bb94a8356e1b96628b7b7bb0c2e46727
(«Gitleaks & compose-lint»). Сырой артефакт после —
artifacts/composelint_after.json.

**Ответственный и следующий шаг:** закрыто.

**Свидетельства:** artifacts/composelint_log.json (до, коммит af43e1a),
artifacts/composelint_after.json (после, коммит 708c154), AVC-02.

**Остаток и пересмотр:** .env — организационная мера, не техническая.
При переходе на Docker secrets или CI-переменные — пересмотр.

---

## F-05: USER_ID_PEPPER закоммичен в docker-compose.yml

**Источник и версия объекта:** ручной анализ git-истории, коммит
c9e988c0041e99577035640a97dd07bf1ebb2ccf («New id mechanism»).

**Указатель:** docker-compose.yml, строки в environment для order_api и
payment_api.

**Заявленный риск:** USER_ID_PEPPER — серверный секрет, из которого
выводятся user_id. Утечка даёт возможность вычислить user_id по
известному secret, то есть подделать запросы от чужого имени.

**Применимость и достижимость:** применимо, реальная утечка в истории git.

**Статус анализа:** подтверждён. Оба инструмента пропустили:
- Gitleaks — 64-символьная hex-строка не прошла энтропийный порог
  правила generic-api-key.
- compose-lint — CL-0020 ищет ключи с PASS/SECRET/TOKEN/KEY, а PEPPER
  в этот список не входит.

**Обоснование и приоритет:** High. Прямая компрометация ключевого
секрета. Обнаружено только ручным анализом, автоматика не справилась.

**Решение и состояние:** исправлено. Вынесено в .env, значение
перегенерировано через openssl rand -hex 32 (старое уже в истории).
В docker-compose.yml — ${USER_ID_PEPPER}.
Коммит 708c1549bb94a8356e1b96628b7b7bb0c2e46727.

**Ответственный и следующий шаг:** закрыто. При дальнейшей ротации —
новый .env и перезапуск API.

**Свидетельства:** git log, коммит c9e988c (источник), AVC-02 (раздел
«Ситуация с USER_ID_PEPPER»).

**Остаток и пересмотр:** .env не коммитится, но и не защищён
техническими мерами. Пересмотр при переходе на secrets manager.

---

## F-06: Уязвимости в Python-зависимостях

**Источник и версия объекта:** pip-audit, artifacts/pip_audit_log.json,
коммит 708c1549bb94a8356e1b96628b7b7bb0c2e46727 (состояние
requirements.txt до фикса).

**Указатель:**
- starlette 1.0.0 — 5 CVE (CVE-2026-48710, CVE-2026-48818, CVE-2026-48817,
  CVE-2026-54283, CVE-2026-54282);
- anyio 4.13.0 — 2 CVE;
- idna 3.12 — 1 CVE;
- multidict 6.7.1 — 1 CVE.

**Заявленный риск:** блокирующая — CVE-2026-48710 (Host-header auth
bypass в Starlette: request.url собирается из Host без валидации,
path-based проверки обходятся). Остальные — либо неприменимы, либо DoS.

**Применимость и достижимость:**
- Starlette — применима, FastAPI под капотом использует Starlette,
  request.url доступен в middleware.
- anyio — нет: TLS к внешним IDN не используется, process pool не
  используется.
- idna — нет: на пользовательском вводе не вызывается.
- multidict — нет: set operations над items view не используются.

**Статус анализа:** подтверждён.

**Обоснование и приоритет:** High для Starlette, Low/None для остальных.
Приоритет по применимости, а не по severity инструмента.

**Решение и состояние:** исправлено. pipx run pip-audit --fix -r
requirements.txt переписал requirements.txt. Итог: starlette 1.3.1,
anyio 4.14.2, idna 3.15, multidict 6.9.1. Контейнеры пересобраны и
работают, повторный pip-audit — «No known vulnerabilities found».
Коммит 542c7bc1ef51dd147f301566734cc299aff076bf («Pip Audit»).

**Ответственный и следующий шаг:** закрыто.

**Свидетельства:** artifacts/pip_audit_log.json (до, коммит 708c154),
повторный прогон «No known vulnerabilities found» (коммит 542c7bc),
AVC-03.

**Остаток и пересмотр:** функциональный регресс после обновления не
прогонялся в полном объёме, только запуск контейнеров. Пересмотр при
обновлении FastAPI.

---

## F-07: CVE в системных пакетах базовых образов

**Источник и версия объекта:** Trivy, artifacts/trivy/*.json,
коммит 21558169aa4a67afc15217a7376844bc44bec7e9 («Trivy scan»).
docker-compose.yml на этом коммите совпадает с 24d9e20 (SBOM).

**Указатель:**
- rabbitmq:3-management — 9 HIGH;
- python:3.13-slim — 56 HIGH + 5 в bundled Python-пакетах;
- postgres:16 — 78 HIGH/CRITICAL (1 CRITICAL: libxml2) + 26 в gosu
  + ssl-cert-snakeoil.key;
- dpage/pgadmin4:8 — 107 HIGH/CRITICAL.

**Заявленный риск:** уязвимости в системных пакетах (libxml2, util-linux,
openssl, libssl3t64 и т.д.), в bundled Python-пакетах внутри образов
(msgpack, setuptools, urllib3), в gosu (Go stdlib).

**Применимость и достижимость:** почти все неприменимы.
- libxml2 — код не парсит XML.
- gosu — используется только при старте контейнера, внешний ввод не
  принимает.
- ssl-cert-snakeoil.key — не используется, Postgres без TLS.
- Python-пакеты внутри python:3.13-slim — не в requirements.txt, не
  импортируются.
- pgadmin4 — вне границы продукта, инструмент разработчика.

**Статус анализа:** подтверждён, но применимость — неприменимо.

**Обоснование и приоритет:** Low. Severity инструмента высокая, но
реальная достижимость в текущей конфигурации нулевая.

**Решение и состояние:** принято, вне границы контроля. Базовые образы
чужие, обновление тега — единственный способ закрыть; риск сломать
совместимость без значимого выигрыша.

**Ответственный и следующий шаг:** пересмотр при появлении Dockerfile и
собственных образов.

**Свидетельства:** artifacts/trivy/*.json, *.txt, *.fixed.json, AVC-05.

**Остаток и пересмотр:** при переходе на production pin по digest и
регулярное обновление базовых образов.

---

## F-08: Отсутствие security-заголовков в API

**Источник и версия объекта:** OWASP ZAP 2.17.1 baseline,
artifacts/zap/order_api_baseline.json,
artifacts/zap/payment_api_baseline.json,
коммит be85db381ef65ad31444473e853bdb4683b5decd («DAST zap»).
Сервисы запущены из состояния docker-compose.yml на коммите 2155816.

**Указатель:** pluginid 90004 (Cross-Origin-Resource-Policy missing,
Low), 10021 (X-Content-Type-Options missing, Low), 10049 (Storable and
Cacheable Content, Informational). Оба API.

**Заявленный риск:** отсутствие security-заголовков. Для API с
HMAC-аутентификацией и без браузерного клиента — hardening, не
уязвимость. MIME-sniffing актуален для старых браузеров, CORP — для
Spectre, Cache-Control — для прокси.

**Применимость и достижимость:** применимо как hardening, не применимо
как атака. Ни один алерт не связан с логикой аутентификации, обработкой
входа или бизнес-логикой.

**Статус анализа:** подтверждён, применимость — hardening.

**Обоснование и приоритет:** Low. Находки пассивного скана без активных
атак.

**Решение и состояние:** принято, hardening. Добавление middleware
потребовало бы правок кода и повторного прогона, выигрыш для текущей
конфигурации минимален.

**Ответственный и следующий шаг:** при добавлении middleware с
заголовками — пересмотр (WARN исчезнут, отдельная цепочка). При
настройке auth в ZAP — покрытие /orders и /payments/*.

**Свидетельства:** artifacts/zap/order_api_baseline.json,
artifacts/zap/payment_api_baseline.json, AVC-06.

**Остаток и пересмотр:** активный скан не выполнялся, аутентифицированные
эндпоинты не покрыты.

---

## Проверки без находок

### Bandit (AVC-01)

- Область: src/, loc = 1454.
- Коммит: af43e1a74a3c562cd27db7f649eec1fc6fa42e24.
- Результат: 0 находок, results: [], errors: [].
- Интерпретация: Bandit не увидел известных паттернов (eval, exec,
  subprocess, pickle, assert, хардкод секретов, try/except/pass). Это
  не значит «код безопасен», это значит «в области src/ сигналов
  плагинов Bandit нет».
- Сырой артефакт: artifacts/bandit_log.json.
- Что НЕ покрыто: авторизация, идемпотентность consumer'ов, конфиг
  RabbitMQ и Docker, зависимости, DAST. Покрыто другими проверками.

### SBOM (AVC-04)

- Инструмент: cyclonedx-py 9.0.2.
- Коммит: 24d9e20742ee3883fb375e9a107a987a6a8859e1.
- Результат: 28 компонентов, все Python, с purl и версиями.
- Интерпретация: SBOM — инвентаризация состава, а не отчёт об
  уязвимостях. Уязвимости в зависимостях ищет pip-audit (F-06). SBOM
  актуален на момент после pip-audit --fix (коммит 542c7bc).
- Сырой артефакт: artifacts/sbom_log.json.
- Ограничение: не построен граф транзитивных зависимостей (плоский
  requirements.txt), не покрыты системные пакеты образов (это Trivy,
  F-07).

---

## Сводка по статусам

| ID | Суть | Статус | Приоритет | Коммит источника | Коммит фикса |
|---|---|---|---|---|---|
| F-01 | Auth-контракт доверял body.user_id | исправлено | High | 1b5c791 | c9e988c |
| F-02 | Невалидный JSON вешал consumer'ов | исправлено | High | 3762185 | 94441d7 |
| F-03 | Field-level malformed JSON вешал payment consumer | исправлено | High | 699d634 | 5344893 |
| F-04 | Секреты в docker-compose.yml | исправлено | High | af43e1a | 708c154 |
| F-05 | USER_ID_PEPPER закоммичен | исправлено | High | c9e988c | 708c154 |
| F-06 | Уязвимости в Python-зависимостях | исправлено | High (Starlette) | 708c154 | 542c7bc |
| F-07 | CVE в системных пакетах образов | принято, вне границы | Low (по достижимости) | 2155816 | — |
| F-08 | Отсутствие security-заголовков | принято, hardening | Low | be85db3 | — |