# AVC-04: состав продукта (SBOM, CycloneDX)

## Что делали
Генерировали SBOM через CycloneDX по requirements.txt, проверяли состав
и наличие транзитивных зависимостей, сверяли версии с результатом
pip-audit --fix.

## Объект до
requirements.txt после pip-audit --fix: anyio 4.14.2, idna 3.15,
multidict 6.9.1, starlette 1.3.1 и остальные пакеты.

## Инструмент
cyclonedx-py 9.0.2 (пакет cyclonedx-bom), cyclonedx-python-lib 11.14.0.
Запуск через pipx:
  pipx run cyclonedx-bom requirements -i requirements.txt \
    -o artifacts/sbom_log.json
Сырой результат: artifacts/sbom_log.json.

## Область
Python-зависимости из requirements.txt. Системные пакеты базовых образов
(python:3.13-slim, postgres:16, rabbitmq:3-management) в SBOM не входят.

## Результат
SBOM содержит 28 компонентов, все типа library. У каждого есть:
- name и version;
- purl
- bom-ref (ссылка на строку в requirements.txt);
- externalReference с типом distribution.

Метаданные: bomFormat CycloneDX, specVersion 1.6, serialNumber
urn:uuid:0f21aeee-0c62-45ca-a52f-86bc5cf4a8bd, timestamp
2026-12-10T06:03:10Z.

Версии в SBOM соответствуют обновлённым после pip-audit --fix:
anyio 4.14.2, idna 3.15, multidict 6.9.1, starlette 1.3.1. Это
подтверждает, что SBOM построен по актуальному requirements.txt,
а не по старому.

## Чего в SBOM нет
- Уязвимостей. SBOM это инвентаризация состава, а не отчёт об
  уязвимостях. CVE и GHSA ищет pip-audit (AVC-03), а SBOM отвечает
  на вопрос "что входит в продукт". Эти два артефакта не заменяют
  друг друга.
- Системных пакетов базовых образов. SBOM построен по requirements.txt,
  то есть только Python-зависимости. 

## Один нюанс: PyYAML
В SBOM есть PyYAML 6.0.3, которого не было в исходном requirements.txt
из первого дампа. Скорее всего, pip-audit --fix добавил его как
транзитивную зависимость при перезаписи файла. SBOM фиксирует то, что
реально в файле сейчас, это корректно.

## Вывод и границы
Подтверждено:
- SBOM построен по актуальному requirements.txt;
- все 28 Python-зависимостей попали в SBOM с purl и версиями;
- версии совпадают с результатом pip-audit --fix.

Не подтверждено и принято как ограничение:
- граф транзитивных зависимостей не построен (плоский requirements.txt);

Пересмотр: при изменении requirements.txt, при переходе на
cyclonedx-py environment (если появится venv), при добавлении
Dockerfile (тогда SBOM можно строить по образу).