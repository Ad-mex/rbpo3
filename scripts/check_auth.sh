#!/usr/bin/env bash
# Проверка контракта инициатора на основе секрета (T-01/T-02).
#
# Клиент передаёт X-User-Secret, сервер вычисляет user_id = HMAC(pepper, secret).
# Клиент НЕ передаёт user_id. В ответах user_id отсутствует.
#
# Проверяем только поведение API (без HMAC-вычислений в скрипте и без psql):
#   1. без X-User-Secret -> 401
#   2. короткий секрет   -> 400
#   3. валидный секрет, POST /orders -> 201, есть order_id, нет user_id
#   4. валидный секрет, POST /payments/create_account -> 201, нет user_id
#   5. валидный секрет, POST /payments/deposit_account -> 200 (регрессия)
#   6. два разных секрета -> оба 201 (разные пользователи, но не проверяем кто)
#
# Запуск:  ./scripts/check_auth.sh
# Код возврата: 0 = PASS (защищено), 1 = VULNERABLE (не защищено)

set -u

ORDER_API="http://localhost:8001"
PAYMENT_API="http://localhost:8002"
FAIL=0

pass() { echo "  [OK]         $1"; }
fail() { echo "  [VULNERABLE] $1"; FAIL=$((FAIL+1)); }

http_code() {
  curl -s -o /dev/null -w "%{http_code}" "$@"
}

http_body() {
  curl -s "$@"
}

json_get() {
  # $1 = json-строка, $2 = ключ
  echo "$1" | python3 -c "import sys,json; print(json.load(sys.stdin).get('$2',''))" 2>/dev/null || echo ""
}

json_has_key() {
  # $1 = json-строка, $2 = ключ
  echo "$1" | python3 -c "import sys,json; print('yes' if '$2' in json.load(sys.stdin) else 'no')" 2>/dev/null || echo "no"
}

echo "=== Auth contract check (secret + HMAC, T-01/T-02) ==="

# ------------------------------------------------------------
# Тест 1: POST /orders без X-User-Secret -> 401
# ------------------------------------------------------------
echo "--- Test 1: POST /orders, no X-User-Secret ---"
CODE=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -d '{"amount":"10.00","description":"auth-test"}')
echo "  HTTP $CODE"
if [ "$CODE" = "401" ]; then
  pass "POST /orders rejected (401) without X-User-Secret"
else
  fail "POST /orders returned $CODE, expected 401"
fi

# ------------------------------------------------------------
# Тест 2: POST /orders с коротким секретом -> 400
# ------------------------------------------------------------
echo "--- Test 2: POST /orders, X-User-Secret too short ---"
CODE=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: short" \
  -d '{"amount":"10.00","description":"auth-test"}')
echo "  HTTP $CODE"
if [ "$CODE" = "400" ]; then
  pass "POST /orders rejected (400) with short X-User-Secret"
else
  fail "POST /orders returned $CODE, expected 400"
fi

# ------------------------------------------------------------
# Тест 3: POST /orders с валидным секретом -> 201, есть order_id, нет user_id
# ------------------------------------------------------------
echo "--- Test 3: POST /orders, valid X-User-Secret ---"
SECRET_A="auth-test-secret-aaaa-1111"
CODE=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"amount":"10.00","description":"auth-test"}')
echo "  HTTP $CODE"
if [ "$CODE" = "201" ]; then
  pass "POST /orders accepted (201) with valid secret"
else
  fail "POST /orders returned $CODE, expected 201"
fi

RESP=$(http_body -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"amount":"10.00","description":"auth-test"}')
if [ "$(json_has_key "$RESP" order_id)" = "yes" ]; then
  pass "POST /orders response contains order_id"
else
  fail "POST /orders response missing order_id"
fi
if [ "$(json_has_key "$RESP" user_id)" = "no" ]; then
  pass "POST /orders response does NOT contain user_id"
else
  fail "POST /orders response leaks user_id"
fi

# ------------------------------------------------------------
# Тест 4: POST /payments/create_account с валидным секретом -> 201, нет user_id
# ------------------------------------------------------------
echo "--- Test 4: POST /payments/create_account, valid secret ---"
CODE=$(http_code -X POST "$PAYMENT_API/payments/create_account" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"currency":"USD"}')
echo "  HTTP $CODE"
if [ "$CODE" = "201" ]; then
  pass "POST /payments/create_account accepted (201) with valid secret"
else
  fail "POST /payments/create_account returned $CODE, expected 201"
fi

RESP=$(http_body -X POST "$PAYMENT_API/payments/create_account" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"currency":"USD"}')
if [ "$(json_has_key "$RESP" user_id)" = "no" ]; then
  pass "POST /payments/create_account response does NOT contain user_id"
else
  fail "POST /payments/create_account response leaks user_id"
fi

# ------------------------------------------------------------
# Тест 5: POST /payments/deposit_account с валидным секретом -> 200 (регрессия)
# ------------------------------------------------------------
echo "--- Test 5: POST /payments/deposit_account, valid secret (regression) ---"
CODE=$(http_code -X POST "$PAYMENT_API/payments/deposit_account" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"amount":"50.00"}')
echo "  HTTP $CODE"
if [ "$CODE" = "200" ]; then
  pass "POST /payments/deposit_account accepted (200) with valid secret"
else
  fail "POST /payments/deposit_account returned $CODE, expected 200 (regression!)"
fi

# ------------------------------------------------------------
# Тест 6: два разных секрета -> оба 201 (разные пользователи, но не проверяем кто)
# ------------------------------------------------------------
echo "--- Test 6: two different secrets -> both accepted (distinct users) ---"
SECRET_B="auth-test-secret-bbbb-2222"
CODE_A=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"amount":"1.00","description":"a"}')
CODE_B=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_B" \
  -d '{"amount":"1.00","description":"b"}')
echo "  secret A -> HTTP $CODE_A, secret B -> HTTP $CODE_B"
if [ "$CODE_A" = "201" ] && [ "$CODE_B" = "201" ]; then
  pass "both secrets accepted (distinct users, both 201)"
else
  fail "one of the secrets not accepted (A=$CODE_A, B=$CODE_B)"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "[PASS] Auth contract enforced: server derives user_id from X-User-Secret, no leak"
  exit 0
else
  echo "[VULNERABLE] $FAIL check(s) failed"
  exit 1
fi