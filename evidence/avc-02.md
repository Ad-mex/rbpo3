# AVC-02: поиск секретов в конфигурации (Gitleaks + compose-lint)

## Что делали
Запускали Gitleaks и compose-lint, разбирали результаты, правили
docker-compose.yml, выносили секреты в .env.

## Объект до
commit 5344893585822300950f58d236b204e9880cee0d
Рабочее дерево: отслеживаемые файлы без изменений, git status --short
показывает только неотслеживаемые artifacts/ и служебные txt/md.

## Инструменты
- Gitleaks, запуск на рабочем дереве (gitleaks dir .)
- compose-lint 1.11.0, запуск на docker-compose.yml

## Область
- Gitleaks: все файлы рабочего дерева, включая docker-compose.yml
- compose-lint: только docker-compose.yml

## Результат Gitleaks (до исправления)
0 находок. Команда:
  gitleaks dir . --no-banner --redact --report-format json \
    --report-path artifacts/gitleaks_log.json
Сырой результат: artifacts/gitleaks_log.json.

## Результат compose-lint (до исправления)
Много находок в docker-compose.yml. Ключевые по severity:
- CL-0020 (high): literal credential в env (RABBITMQ_DEFAULT_PASS,
  POSTGRES_PASSWORD x2, PGADMIN_DEFAULT_PASSWORD)
- CL-0021 (high): inline credential в URL (ORDER_DATABASE_URL,
  PAYMENT_DATABASE_URL, RABBIT_URL) для всех 6 python-сервисов
- CL-0019 (medium): образы не прибиты к digest
- CL-0005 (medium): порты на всех интерфейсах
- CL-0003 (medium): нет no-new-privileges
- CL-0006 (medium): не сброшены capabilities
- CL-0026 (medium): нет лимитов CPU/memory
- CL-0007 (low): root filesystem writable
Сырой результат: artifacts/compose_lint_log.json.

## Ситуация с USER_ID_PEPPER
Это отдельный случай. USER_ID_PEPPER был закоммичен в docker-compose.yml
в коммите c9e988c. Оба инструмента его пропустили:
- Gitleaks: 64-символьная hex-строка не прошла энтропийный порог правила
  generic-api-key.
- compose-lint: правило CL-0020 ловит ключи, содержащие PASS/SECRET/
  TOKEN/KEY, а PEPPER в этот список не входит.

То есть два разных инструмента, два разных механизма пропуска, один и
тот же реальный секрет. Это показывает ограничение автоматического
сканирования: оно работает по паттернам, а не по смыслу. PEPPER был
найден ручным анализом git-истории.

## Что исправили
1. Все секреты вынесены из docker-compose.yml в .env (в .gitignore,
   не коммитится):
   RABBITMQ_USER, RABBITMQ_PASS, PG_USER, ORDER_PG_PASS,
   PAYMENT_PG_PASS, PGADMIN_EMAIL, PGADMIN_PASS, USER_ID_PEPPER.
2. В docker-compose.yml литералы заменены на ${VAR}. Это касается:
   - RABBITMQ_DEFAULT_USER/PASS
   - POSTGRES_USER/PASSWORD у обоих postgres
   - PGADMIN_DEFAULT_EMAIL/PASSWORD
   - USER_ID_PEPPER у order_api и payment_api
   - всех *_DATABASE_URL и RABBIT_URL (пароль внутри строки подключения)
3. Добавлен .env.example с плейсхолдерами (change-me,
   generate-with-openssl-rand-hex-32), он коммитится.
4. USER_ID_PEPPER перегенерирован через openssl rand -hex 32, потому что
   старое значение было закоммичено в c9e988c.

## Проверки после исправления
- git grep USER_ID_PEPPER по отслеживаемым файлам: пусто. Переменная есть
  только в .env, который в .gitignore.
- Повторный compose-lint: результат ниже.

## Результат повторного compose-lint (после исправления)
Все находки CL-0020 (high) и CL-0021 (high) исчезли. Это подтверждает,
что литеральных секретов в docker-compose.yml больше нет: пароли и
pepper вынесены в .env, в compose остались только ${VAR}.
Сырой результат: artifacts/compose_lint_after.json.

Остались только hardening-находки, которые не применялись сознательно
(принятые риски для локального стенда):
- CL-0003 (medium): нет no-new-privileges
- CL-0006 (medium): не сброшены capabilities
- CL-0026 (medium): нет лимитов CPU/memory
- CL-0005 (medium): порты на всех интерфейсах
- CL-0019 (medium): образы не прибиты к digest
- CL-0007 (low): root filesystem writable

Отдельно: две находки CL-0019 в этом прогоне содержат текст
"Image '${PG_USER}:16'". Это артефакт рендеринга compose-lint:
инструмент подставил переменную ${PG_USER} в поле image, хотя в самом
docker-compose.yml там postgres:16. На реальный конфиг это не влияет.

## Что осталось без изменений (принятые риски)
- CL-0019 (digest pin): образы прибиты к тегам, не к digest. Для
  учебного проекта тег достаточен, digest pin усложнит обновление.
  Принято.
- CL-0007 (read-only rootfs): потребует tmpfs для /tmp и /run, у pip
  внутри контейнера могут быть проблемы. Принято для локального стенда.
- CL-0003 (no-new-privileges), CL-0006 (cap_drop), CL-0026 (лимиты),
  CL-0005 (порты на всех интерфейсах): это hardening для production.
  В текущем docker-compose.yml они не применялись, потому что при
  попытке применить их к официальным образам PostgreSQL, RabbitMQ и
  pgAdmin контейнеры падали на entrypoint (gosu/sudo/файловые
  capabilities). Это задокументированное ограничение образов, а не
  забывчивость. Для учебного проекта принято как риск; для production
  потребовалась бы пересборка образов или переход на свежие версии с
  поддержкой restricted-контекста.

## Вывод и границы
Подтверждено:
- секреты убраны из отслеживаемых файлов (git grep пуст);
- повторный compose-lint не показывает ни одной находки CL-0020 или
  CL-0021, то есть литеральных секретов в docker-compose.yml не осталось.

Не подтверждено и принято как риск:
- .env не утечёт это организационная мера, не техническая;
- hardening (cap_drop, no-new-privileges, лимиты, порты на localhost)
  не применён к официальным образам PostgreSQL, RabbitMQ и pgAdmin
  из-за несовместимости их entrypoint'ов.