#!/usr/bin/env bash
# Минимальная проверка DLQ с двойной верификацией (API + rabbitmqctl).
#
# Старый код (без reject):  сообщение висит unacked -> DLQ пуст -> FAIL
# Новый код (с reject):     сообщение уходит в DLQ       -> PASS
#
# Запуск:  ./scripts/minimal_dlq.sh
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
try:
    d = json.load(sys.stdin)
except Exception:
    print('NOT_FOUND'); sys.exit()
if 'name' not in d:
    print('NOT_FOUND'); sys.exit()
print(d.get('$2', ''))
"
}

# ---------- rabbitmqctl ----------
# $1 = очередь, $2 = номер колонки (2 = messages, 3 = unacked)
rmq_field() {
  docker compose exec -T rabbitmq rabbitmqctl list_queues -q name messages messages_unacknowledged 2>/dev/null \
    | awk -v q="$1" -v col="$2" '$1==q {print $col}'
}

# ---------- purge (через rabbitmqctl, мгновенно) ----------
purge() {
  docker compose exec -T rabbitmq rabbitmqctl purge_queue "$1" >/dev/null 2>&1
}

# ---------- publish ----------
publish() {
  curl -s -u "$AUTH" -X POST "$API/exchanges/$VHOST/orders/publish" \
    -H "Content-Type: application/json" \
    -d "{\"properties\":{},\"routing_key\":\"$1\",\"payload\":\"$2\",\"payload_encoding\":\"string\"}"
}

# ---------- сброс состояния: рестарт consumer'ов + purge ----------
# purge_queue удаляет только ready-сообщения; unacked висят до закрытия
# соединения. Рестарт закрывает соединение -> unacked возвращаются в ready ->
# purge их удаляет.
reset_queues() {
  echo "  [reset] restarting consumers to release unacked messages..."
  docker compose restart payment_consumer_worker order_consumer_worker >/dev/null 2>&1
  sleep 6
  for q in order.status order.payment order.status.dlq order.payment.dlq; do
    purge "$q"
  done
  sleep 1
}

# ---------- ждём стабилизации по rabbitmqctl ----------
wait_rmq() {
  local q="$1" exp_m="$2" exp_u="$3" timeout="${4:-30}"
  local i m u
  for i in $(seq 1 "$timeout"); do
    m=$(rmq_field "$q" 2)
    u=$(rmq_field "$q" 3)
    if [ "$m" = "$exp_m" ] && [ "$u" = "$exp_u" ]; then
      return 0
    fi
    sleep 1
  done
  return 1
}

# ---------- двойная проверка одного утверждения ----------
# Сначала ждём, пока API догонит rabbitmqctl (кэш ~5 сек), потом сверяем.
assert_both() {
  local q="$1" exp_m="$2" exp_u="$3" desc="$4"
  local api_m api_u rmq_m rmq_u i

  rmq_m=$(rmq_field "$q" 2)
  rmq_u=$(rmq_field "$q" 3)

  # ждём, пока API догонит rabbitmqctl (до 30 сек)
  for i in $(seq 1 30); do
    api_m=$(api_field "$q" messages)
    api_u=$(api_field "$q" messages_unacknowledged)
    if [ "$api_m" = "$rmq_m" ] && [ "$api_u" = "$rmq_u" ]; then
      break
    fi
    sleep 1
  done

  # 1) сверка API vs rabbitmqctl
  if [ "$api_m" != "$rmq_m" ] || [ "$api_u" != "$rmq_u" ]; then
    echo "  [FAIL] $desc: $q API($api_m/$api_u) != rmq($rmq_m/$rmq_u) — API did not catch up in 30s"
    FAIL=$((FAIL+1))
    return
  fi

  # 2) утверждение по rabbitmqctl (истина)
  if [ "$rmq_m" = "$exp_m" ] && [ "$rmq_u" = "$exp_u" ]; then
    echo "  [OK]   $desc: $q rmq=$rmq_m/$rmq_u (API agrees)"
  else
    echo "  [FAIL] $desc: $q expected $exp_m/$exp_u, got rmq=$rmq_m/$rmq_u (API=$api_m/$api_u)"
    FAIL=$((FAIL+1))
  fi
}

# ---------- один тест ----------
check_case() {
  local rk="$1" queue="$2" dlq="$3" name="$4"

  echo "--- $name ---"

  echo -n "  publish not-a-json -> $rk: "
  publish "$rk" "not-a-json"
  echo

  # основная очередь должна опустеть (consumer сделал ack/reject)
  # на старом коде сообщение висит unacked -> FAIL
  if ! wait_rmq "$queue" 0 0 30; then
    echo "  [FAIL] $name: $queue not empty after 30s: rmq=$(rmq_field "$queue" 2)/$(rmq_field "$queue" 3) API=$(api_field "$queue" messages)/$(api_field "$queue" messages_unacknowledged)"
    FAIL=$((FAIL+1))
    return
  fi
  assert_both "$queue" 0 0 "$name: $queue drained"

  # сообщение должно оказаться в DLQ
  # на старом коде DLQ пуст -> FAIL
  if ! wait_rmq "$dlq" 1 0 30; then
    echo "  [FAIL] $name: $dlq expected 1/0, got rmq=$(rmq_field "$dlq" 2)/$(rmq_field "$dlq" 3) API=$(api_field "$dlq" messages)/$(api_field "$dlq" messages_unacknowledged)"
    FAIL=$((FAIL+1))
    return
  fi
  assert_both "$dlq" 1 0 "$name: $dlq received message"
}

echo "=== DLQ behavior check (API + rabbitmqctl) ==="
reset_queues

check_case "order.payment_success" "order.status"  "order.status.dlq"  "order consumer"
check_case "order.created"         "order.payment" "order.payment.dlq" "payment consumer"

echo
if [ "$FAIL" -eq 0 ]; then
  echo "[PASS] DLQ works for both consumers (API and rabbitmqctl agree)"
  exit 0
else
  echo "[FAIL] $FAIL check(s) failed"
  exit 1
fi