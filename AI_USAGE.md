# Использование генеративного ИИ

## Поиск уязвимостей

- Участник: M1
- Задача: найти дефекты auth-контракта и обработки сообщений и разобрать результаты автоматизированных проверок
- Использование ИИ: помогал искать уязвимости и предлагать, как их проверить и исправить
- В проект вошло: находки F-01…F-08, исправления auth-контракта и DLQ, отчёты проверок. В реестр попали только результаты, которые подтвердились запуском скриптов или сканеров
- Проверка человеком: M1 воспроизвёл дефекты и повторно проверил исправления (`scripts/check_auth.sh`, `scripts/minimal_dlq.sh`, `scripts/check_dlq_fields.sh`, Bandit, Gitleaks, compose-lint, pip-audit, CycloneDX, Trivy, ZAP) и сверил выводы с логами. M2 на коде `c1dc166` повторно прогнал три скрипта и Bandit: три скрипта дали `[PASS]`, у Bandit `results` и `errors` пустые
- Связанный результат: `findings_register.md` F-01…F-08, `evidence/avc-01-bandit.md` … `evidence/avc-06-zap.md`, `security.md`. Повтор M2: `artifacts/m2_check_auth.log`, `artifacts/m2_minimal_dlq.log`, `artifacts/m2_dlq_fields.log`, `artifacts/m2_bandit.json`, запись M2 в `CONTRIBUTIONS.md`

## Формулирование финальных результатов

- Участник: M1, M2
- Задача: сформулировать паспорт проекта, требования и угрозы, реестр, индекс свидетельств, решение о выпуске и описание вклада
- Использование ИИ: помогал формулировать финальные тексты. Ответ модели не использовался как подтверждение свойства безопасности
- В проект вошло: формулировки в `PROJECT.md`, `security.md`, `findings_register.md`, `evidence_index.md`, `release_decision.md` и `CONTRIBUTIONS.md` после правки человеком
- Проверка человеком: M1 сверил требования, угрозы, решения и итог выпуска с кодом, коммитами и сохранёнными артефактами. M2 сверил свою часть `CONTRIBUTIONS.md` с выводом прогонов на `c1dc166`
- Связанный результат: `PROJECT.md`, `security.md`, `findings_register.md`, `evidence_index.md`, `release_decision.md`, `CONTRIBUTIONS.md`
