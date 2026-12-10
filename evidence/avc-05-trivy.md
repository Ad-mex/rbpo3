# AVC-05: сканирование контейнерных образов (Trivy)

## Что делали
Сканировали четыре базовых образа проекта через Trivy, разделяли
находки по применимости к продукту, фиксировали результаты.

## Объект
docker-compose.yml с образами python:3.13-slim, postgres:16,
rabbitmq:3-management, dpage/pgadmin4:8.

## Инструмент
aquasec/trivy:latest, запуск через Docker, severity HIGH,CRITICAL.
Для каждого образа два прогона: полный и с --ignore-unfixed.
Сырые результаты: artifacts/trivy/<image>.json, <image>.txt,
<image>.fixed.json.

## Область
Системные пакеты внутри базовых образов. Python-зависимости
проекта покрывает pip-audit (AVC-03), конфигурацию compose -
compose-lint (AVC-02). Trivy эти области не пересекает.

## Результат
Сводка по образам, HIGH/CRITICAL:

  rabbitmq:3-management (ubuntu 24.04)
    Total: 9 (HIGH: 9, CRITICAL: 0)
  python:3.13-slim (debian 13.8)
    Total: 56 (HIGH: 56, CRITICAL: 0), плюс 5 в Python-пакетах
  postgres:16 (debian 13.8)
    Total: 78 (HIGH: 77, CRITICAL: 1), плюс 26 в gosu
    плюс 1 secret: /etc/ssl/private/ssl-cert-snakeoil.key
  dpage/pgadmin4:8 (alpine 3.21.0)
    Total: 107 (HIGH: 104, CRITICAL: 3)

## Интерпретация
Все находки - системные пакеты базовых образов, а не код
проекта. У большинства есть fix_versions, но применить их можно
только пересборкой образа, а своих Dockerfile у проекта нет.
Разбор по конкретным находкам:

- libxml2 CVE-2026-6653 (CRITICAL, postgres):
  Denial of Service через crafted XML. Код проекта не парсит XML
  и не передаёт его в libxml2. Не применимо.

- gosu (postgres, 26 находок, включая CRITICAL CVE-2025-68121):
  утилита сброса привилегий внутри образа Postgres. Используется
  только при старте контейнера, не в рантайме, внешний ввод не
  принимает. Не применимо.

- ssl-cert-snakeoil.key (postgres, HIGH, secret):
  дефолтный self-signed ключ Debian, создаётся при установке пакета
  ssl-cert. Postgres в compose слушает без TLS, ключ не
  используется. Ложноположительное срабатывание по паттерну
  BEGIN PRIVATE KEY.

- Python-пакеты внутри python:3.13-slim (msgpack, setuptools,
  urllib3, 5 HIGH): это пакеты, которые поставляет сам базовый
  образ, а не requirements.txt проекта. В зависимостях проекта их
  нет, нигде в коде не используются. Не применимо.

- dpage/pgadmin4:8 (104 HIGH, 3 CRITICAL):
  внутренности Alpine и Python-пакетов pgAdmin. pgAdmin
  используется как инструмент разработчика для просмотра БД, не
  входит в границу продукта. Вне области оценки.

- rabbitmq:3-management (9 HIGH):
  apt, gpgv, libssl3t64. Все с fix_versions. Не используются в коде.

## Решение
Принять как риск. Базовые образы не наши, обновление тега -
единственный способ закрыть находки, для этого проекта это не
даёт ничего кроме риска сломать совместимость. pgAdmin вынесен за
границу продукта. Находки зафиксированы в
findings-register.md как "принято, вне границы контроля".

## Границы
Trivy не смотрит Python-код проекта (это pip-audit, AVC-03) и не
смотрит docker-compose.yml (это compose-lint, AVC-02). Он отвечает
только за ОС-слой базовых образов. Находки в этом слое не
устраняются на стороне проекта без пересборки образов.

## Пересмотр
При появлении Dockerfile и собственных образов (тогда Trivy будет
сканировать именно их, и находки станут применимыми). При переходе
на production (там обновление базовых образов и pin по digest
становится обязательным). При добавлении CI (Trivy встраивается в
пайплайн с --exit-code по согласованному порогу).