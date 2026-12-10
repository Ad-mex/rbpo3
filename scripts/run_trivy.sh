#!/usr/bin/env bash
# scripts/run_trivy.sh
# Сканирует базовые образы проекта через Trivy.
# Результаты: artifacts/trivy/<image>.json и <image>.txt
# Запуск: ./scripts/run_trivy.sh

set -u

OUT_DIR="artifacts/trivy"
TRIVY_IMAGE="aquasec/trivy:latest"
SEVERITY="HIGH,CRITICAL"

# Образы, которые использует docker-compose.yml
IMAGES=(
  "python:3.13-slim"
  "postgres:16"
  "rabbitmq:3-management"
  "dpage/pgadmin4:8"
)

mkdir -p "$OUT_DIR"

# Имя файла из имени образа: python:3.13-slim -> python_3.13-slim
sanitize() {
  echo "$1" | tr '/:' '__'
}

FAIL=0

for image in "${IMAGES[@]}"; do
  name=$(sanitize "$image")
  echo "=== Trivy: $image ==="

  # Полный прогон (все HIGH/CRITICAL, включая те, у которых нет фикса)
  echo "  [1/2] full scan (all HIGH/CRITICAL)"
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$(pwd)/${OUT_DIR}:/out" \
    "$TRIVY_IMAGE" image \
    --severity "$SEVERITY" \
    --format json \
    --output "/out/${name}.json" \
    "$image" >/dev/null
  rc=$?
  if [ $rc -ne 0 ]; then
    echo "  [FAIL] full scan $image exit=$rc"
    FAIL=$((FAIL+1))
    continue
  fi

  # Человекочитаемый отчёт
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$(pwd)/${OUT_DIR}:/out" \
    "$TRIVY_IMAGE" image \
    --severity "$SEVERITY" \
    --format table \
    --output "/out/${name}.txt" \
    "$image" >/dev/null

  # Только те, у которых есть фикс
  echo "  [2/2] only fixed (--ignore-unfixed)"
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$(pwd)/${OUT_DIR}:/out" \
    "$TRIVY_IMAGE" image \
    --severity "$SEVERITY" \
    --ignore-unfixed \
    --format json \
    --output "/out/${name}.fixed.json" \
    "$image" >/dev/null

  # Короткая сводка по количеству
  full_count=$(python3 -c "
import json,sys
try:
    d=json.load(open('${OUT_DIR}/${name}.json'))
except Exception:
    print('?'); sys.exit()
n=0
for r in d.get('Results',[]):
    n+=len(r.get('Vulnerabilities') or [])
print(n)
")
  fixed_count=$(python3 -c "
import json,sys
try:
    d=json.load(open('${OUT_DIR}/${name}.fixed.json'))
except Exception:
    print('?'); sys.exit()
n=0
for r in d.get('Results',[]):
    n+=len(r.get('Vulnerabilities') or [])
print(n)
")
  echo "  total HIGH/CRITICAL: $full_count (with fix: $fixed_count)"
  echo
done

echo "=== Done ==="
echo "Reports in: $OUT_DIR"
echo "Files per image: <name>.json, <name>.txt, <name>.fixed.json"

if [ "$FAIL" -ne 0 ]; then
  echo "[WARN] $FAIL image(s) failed to scan"
  exit 1
fi