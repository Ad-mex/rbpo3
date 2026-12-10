# AVC-06: динамический анализ (OWASP ZAP Baseline)

## Что делали
Запускали ZAP Baseline против order_api и payment_api в Docker-сети
rbpo3_default. Смотрели публичные эндпоинты, собирали алерты,
интерпретировали результаты.

## Объект
Работающие контейнеры ms_order_api (порт 8001) и ms_payment_api
(порт 8002) в сети rbpo3_default.

## Инструмент
ghcr.io/zaproxy/zaproxy:stable, ZAP 2.17.1, режим zap-baseline.py
(пассивный скан, без активных атак). Флаг -I, чтобы не падать с
exit code 2 при наличии WARN.
Сырые результаты: artifacts/zap/order_api_baseline.json,
artifacts/zap/payment_api_baseline.json, плюс HTML-версии.

## Область
Публичные эндпоинты обоих API: /, /docs, /openapi.json,
/robots.txt, /sitemap.xml. Аутентифицированные эндпоинты
(/orders, /payments/create_account, /payments/deposit_account)
не покрыты, потому что baseline не подставляет кастомный заголовок
X-User-Secret без отдельной конфигурации аутентификации.
Активные атаки (active scan) не выполнялись.

## Результат
Оба API показали одинаковый набор алертов. Находок High и Medium
risk нет.

order_api (http://ms_order_api:8001):
- Cross-Origin-Resource-Policy Header Missing, Low (Medium),
  pluginid 90004. Заголовок CORP не установлен.
- X-Content-Type-Options Header Missing, Low (Medium),
  pluginid 10021. Заголовок X-Content-Type-Options не установлен
  в nosniff.
- Storable and Cacheable Content, Informational (Medium),
  pluginid 10049. Нет Cache-Control, прокси может кэшировать
  ответы (3 инстанса: /, /robots.txt, /sitemap.xml).

payment_api (http://ms_payment_api:8002):
- те же три алерта, те же pluginid. У Storable and Cacheable
  Content 2 инстанса: / и /sitemap.xml.

Инсайты ZAP по обоим API: 2 эндпоинта, оба GET, оба
application/json, 50% ответов 2xx, 50% 4xx. Это подтверждает, что
ZAP реально обошёл API и получил ответы, а не упал на соединении.

## Интерпретация
Все три алерта - это отсутствие security-заголовков, то есть
hardening, а не уязвимости. Для API с HMAC-аутентификацией и без
браузерного клиента:
- Cross-Origin-Resource-Policy не критичен, потому что API не
  отдаёт ресурсы браузеру.
- X-Content-Type-Options полезен, но не блокирует атаки на API,
  он защищает старые браузеры от MIME-sniffing.
- Storable and Cacheable Content не критичен, потому что ответы
  ({"service": "ok"} и OpenAPI-схема) не содержат чувствительных
  данных. Если бы в ответах были персональные данные, это было бы
  серьёзнее.

Ни одна из находок не связана с логикой аутентификации, обработкой
входа или бизнес-логикой. Это ожидаемо: baseline-скан пассивный,
он не подставляет заголовки и не атакует эндпоинты.

## Решение
Принять как риск. Добавление security-заголовков потребовало бы
правок кода (middleware в FastAPI) и повторного прогона, а выигрыш
для текущей конфигурации минимален. Находки зафиксированы в
findings-register.md как "принято, hardening".

## Границы
Не покрыты:
- аутентифицированные эндпоинты (baseline не подставляет
  X-User-Secret);
- активный скан (attacks) не выполнялся;
- бизнес-логика (создание заказа, оплата, отмена) не проверялась
  на предмет логических ошибок - это область ручного тестирования,
  а не DAST.

## Пересмотр
При добавлении middleware с security-заголовками (тогда WARN
исчезнут, и это будет отдельная цепочка). При настройке
аутентификации в ZAP (context-файл с X-User-Secret), чтобы покрыть
эндпоинты /orders и /payments/*. При переходе на production (там
security-заголовки и Cache-Control становятся обязательными).