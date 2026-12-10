#!/usr/bin/env bash
# Проверка F-03: сообщение с валидным JSON, но недостающими полями
# (есть order_id, нет user_id) в order.payment.
#
# ДО фикса (второй цикл без try/except):
#   consumer падает на body["user_id"] -> сообщение висит unacked, DLQ пуст -> FAIL
# ПОСЛЕ фикса (try/except + reject):
#   сообщение уходит в DLQ -> PASS
#
# reset_queues вызывается ПЕРЕД КАЖДЫМ тестом, поэтому каждый тест
# стартует с 0/0 и накопления unacked нет.
#
# Запуск:  ./scripts/check_dlq_fields.sh
# Код возврата: 0 = PASS, 1 = FAIL

set -u

API="http://localhost:15672/api"
AUTH="guest:guest"
VHOST="%2F"
FAIL=0

# ---------- API ----------
api_field() {
  curl -s -u "$AUTH" "$API/queues/$VHOST/$1" | python3 -c "
import sys, json
try: d = json.load(sys.stdin)
except Exception: print('NOT_FOUND'); sys.exit()
if 'name' not in d: print('NOT_FOUND'); sys.exit()
print(d.get('$2', ''))
"
}

# ---------- rabbitmqctl ----------
rmq_field() {
  docker compose exec -T rabbitmq rabbitmqctl list_queues -q name messages messages_unacknowledged 2>/dev/null \
    | awk -v q="$1" -v col="$2" '$1==q {print $col}'
}

purge() {
  docker compose exec -T rabbitmq rabbitmqctl purge_queue "$1" >/dev/null 2>&1
}

# ---------- сброс: рестарт consumer'а + purge ----------
# Вызывается ПЕРЕД КАЖДЫМ тестом, чтобы unacked от предыдущего теста
# не накапливались. purge_queue удаляет только ready-сообщения;
# unacked висят до закрытия соединения -> рестарт consumer'а обязателен.
reset_queues() {
  echo "  [reset] stopping payment consumer to release unacked..."
  docker compose stop payment_consumer_worker >/dev/null 2>&1
  # ждём, пока RabbitMQ вернёт unacked в ready
  local i m u
  for i in $(seq 1 30); do
    m=$(rmq_field "order.payment" 2)
    u=$(rmq_field "order.payment" 3)
    if [ "$u" = "0" ]; then break; fi
    sleep 1
  done
  # теперь purge удалит всё (ready + вернувшиеся unacked)
  for q in order.payment order.payment.dlq; do
    purge "$q"
  done
  # проверяем, что реально 0/0
  for i in $(seq 1 30); do
    m=$(rmq_field "order.payment" 2)
    u=$(rmq_field "order.payment" 3)
    if [ "$m" = "0" ] && [ "$u" = "0" ]; then break; fi
    sleep 1
  done
  # запускаем consumer обратно
  docker compose start payment_consumer_worker >/dev/null 2>&1
  # ждём, пока consumer напишет Started
  for i in $(seq 1 30); do
    if docker compose logs payment_consumer_worker 2>&1 | grep -q "PaymentConsumer] Started"; then break; fi
    sleep 1
  done
  sleep 1
}

# ---------- публикация (payload корректно экранируется через json.dumps) ----------
publish() {
  local rk="$1" payload="$2"
  local body
  body=$(python3 -c "
import json, sys
print(json.dumps({
    'properties': {},
    'routing_key': sys.argv[1],
    'payload': sys.argv[2],
    'payload_encoding': 'string',
}))
" "$rk" "$payload")
  curl -s -u "$AUTH" -X POST "$API/exchanges/$VHOST/orders/publish" \
    -H "Content-Type: application/json" \
    -d "$body"
}

# ---------- ждём по rabbitmqctl ----------
wait_rmq() {
  local q="$1" exp_m="$2" exp_u="$3" timeout="${4:-30}"
  local i m u
  for i in $(seq 1 "$timeout"); do
    m=$(rmq_field "$q" 2)
    u=$(rmq_field "$q" 3)
    if [ "$m" = "$exp_m" ] && [ "$u" = "$exp_u" ]; then return 0; fi
    sleep 1
  done
  return 1
}

# ---------- двойная проверка ----------
assert_both() {
  local q="$1" exp_m="$2" exp_u="$3" desc="$4"
  local api_m api_u rmq_m rmq_u i
  rmq_m=$(rmq_field "$q" 2)
  rmq_u=$(rmq_field "$q" 3)
  for i in $(seq 1 30); do
    api_m=$(api_field "$q" messages)
    api_u=$(api_field "$q" messages_unacknowledged)
    if [ "$api_m" = "$rmq_m" ] && [ "$api_u" = "$rmq_u" ]; then break; fi
    sleep 1
  done
  if [ "$api_m" != "$rmq_m" ] || [ "$api_u" != "$rmq_u" ]; then
    echo "  [FAIL] $desc: $q API($api_m/$api_u) != rmq($rmq_m/$rmq_u) — API did not catch up"
    FAIL=$((FAIL+1)); return
  fi
  if [ "$rmq_m" = "$exp_m" ] && [ "$rmq_u" = "$exp_u" ]; then
    echo "  [OK]   $desc: $q rmq=$rmq_m/$rmq_u (API agrees)"
  else
    echo "  [FAIL] $desc: $q expected $exp_m/$exp_u, got rmq=$rmq_m/$rmq_u (API=$api_m/$api_u)"
    FAIL=$((FAIL+1))
  fi
}

# ---------- один тест ----------
# $1 = order_id (uuid), $2 = payload, $3 = описание
run_case() {
  local order_id="$1" payload="$2" name="$3"

  echo "--- $name ---"
  reset_queues

  echo "  publish -> $payload"
  local resp
  resp=$(publish "order.created" "$payload")
  echo "  response: $resp"

  if ! echo "$resp" | grep -q '"routed":true'; then
    echo "  [FAIL] message was not routed (response: $resp)"
    FAIL=$((FAIL+1))
    return
  fi

  if ! wait_rmq "order.payment" 0 0 30; then
    echo "  [FAIL] order.payment not empty after 30s: rmq=$(rmq_field order.payment 2)/$(rmq_field order.payment 3) — message hung unacked (F-03 reproduced)"
    FAIL=$((FAIL+1))
    return
  fi
  assert_both "order.payment" 0 0 "order.payment drained"

  if ! wait_rmq "order.payment.dlq" 1 0 30; then
    echo "  [FAIL] order.payment.dlq expected 1/0, got rmq=$(rmq_field order.payment.dlq 2)/$(rmq_field order.payment.dlq 3)"
    FAIL=$((FAIL+1))
    return
  fi
  assert_both "order.payment.dlq" 1 0 "order.payment.dlq received message"
}

echo "=== F-03: message with valid JSON but missing fields (order.payment) ==="

# ---------- Тест 1: есть order_id, нет user_id -> KeyError ----------
ORDER_ID=$(python3 -c "import uuid; print(uuid.uuid4())")
PAYLOAD1="{\"order_id\":\"$ORDER_ID\"}"
run_case "$ORDER_ID" "$PAYLOAD1" "Test 1: {order_id} only (no user_id)"

# ---------- Тест 2: amount не число -> Decimal error ----------
ORDER_ID2=$(python3 -c "import uuid; print(uuid.uuid4())")
USER_ID2=$(python3 -c "import uuid; print(uuid.uuid4())")
PAYLOAD2="{\"order_id\":\"$ORDER_ID2\",\"user_id\":\"$USER_ID2\",\"amount\":\"not-a-number\",\"description\":\"x\",\"created_at\":\"2026-01-01T00:00:00\"}"
run_case "$ORDER_ID2" "$PAYLOAD2" "Test 2: {order_id, user_id, amount=not-a-number}"

echo
if [ "$FAIL" -eq 0 ]; then
  echo "[PASS] F-03 fixed: field-level malformed messages go to DLQ"
  exit 0
else
  echo "[FAIL] $FAIL check(s) failed — F-03 reproduced (messages hung unacked, DLQ empty)"
  exit 1
fi