#!/usr/bin/env bash
# Проверка контракта инициатора на основе секрета (T-01/T-02).
#
# Клиент передаёт X-User-Secret, сервер вычисляет user_id = HMAC(pepper, secret).
# Клиент НЕ передаёт user_id — сервер знает его сам.
#
# Проверяем:
#   1. без X-User-Secret -> 401 (было 201 — VULNERABLE)
#   2. короткий секрет   -> 400
#   3. с секретом        -> 201, user_id вычислен
#   4. тот же секрет     -> тот же user_id (детерминизм)
#   5. другой секрет     -> другой user_id
#   6. order_api и payment_api дают одинаковый user_id для одного секрета
#   7. deposit_account с секретом -> 200 (регрессия)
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

extract_user_id() {
  python3 -c "import sys,json; print(json.load(sys.stdin).get('user_id',''))"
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
  fail "POST /orders returned $CODE, expected 401 (API trusts body.user_id?)"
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
  fail "POST /orders returned $CODE, expected 400 (short secret)"
fi

# ------------------------------------------------------------
# Тест 3: POST /orders с секретом -> 201, user_id вычислен
# ------------------------------------------------------------
echo "--- Test 3: POST /orders, valid X-User-Secret ---"
SECRET_A="auth-test-secret-aaaa-1111"
RESP=$(http_body -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"amount":"10.00","description":"auth-test"}')
CODE=$(echo "$RESP" | python3 -c "import sys,json; d=json.load(sys.stdin); print('201' if 'order_id' in d else 'ERR')" 2>/dev/null || echo "ERR")
USER_ID_A=$(echo "$RESP" | extract_user_id)
echo "  user_id: $USER_ID_A"
if [ -n "$USER_ID_A" ] && [ "$USER_ID_A" != "" ]; then
  pass "POST /orders accepted, user_id derived: $USER_ID_A"
else
  fail "POST /orders did not return user_id (response: $RESP)"
fi

# ------------------------------------------------------------
# Тест 4: тот же секрет -> тот же user_id (детерминизм)
# ------------------------------------------------------------
echo "--- Test 4: same secret -> same user_id (determinism) ---"
RESP=$(http_body -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"amount":"5.00","description":"auth-test-2"}')
USER_ID_A2=$(echo "$RESP" | extract_user_id)
echo "  user_id: $USER_ID_A2"
if [ "$USER_ID_A" = "$USER_ID_A2" ]; then
  pass "same secret -> same user_id ($USER_ID_A)"
else
  fail "same secret -> different user_id ($USER_ID_A vs $USER_ID_A2)"
fi

# ------------------------------------------------------------
# Тест 5: другой секрет -> другой user_id
# ------------------------------------------------------------
echo "--- Test 5: different secret -> different user_id ---"
SECRET_B="auth-test-secret-bbbb-2222"
RESP=$(http_body -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_B" \
  -d '{"amount":"1.00","description":"auth-test-3"}')
USER_ID_B=$(echo "$RESP" | extract_user_id)
echo "  user_id: $USER_ID_B"
if [ -n "$USER_ID_B" ] && [ "$USER_ID_B" != "$USER_ID_A" ]; then
  pass "different secret -> different user_id ($USER_ID_B != $USER_ID_A)"
else
  fail "different secret -> same user_id ($USER_ID_B == $USER_ID_A)"
fi

# ------------------------------------------------------------
# Тест 6: order_api и payment_api дают одинаковый user_id для одного секрета
# ------------------------------------------------------------
echo "--- Test 6: order_api and payment_api agree on user_id ---"
RESP=$(http_body -X POST "$PAYMENT_API/payments/create_account" \
  -H "Content-Type: application/json" \
  -H "X-User-Secret: $SECRET_A" \
  -d '{"currency":"USD"}')
PAYMENT_UID=$(echo "$RESP" | extract_user_id)
echo "  order_api   user_id: $USER_ID_A"
echo "  payment_api user_id: $PAYMENT_UID"
if [ "$USER_ID_A" = "$PAYMENT_UID" ]; then
  pass "order_api and payment_api derive same user_id"
else
  fail "order_api ($USER_ID_A) != payment_api ($PAYMENT_UID) — USER_ID_PEPPER mismatch?"
fi

# ------------------------------------------------------------
# Тест 7: deposit_account с секретом -> 200 (регрессия)
# ------------------------------------------------------------
echo "--- Test 7: POST /payments/deposit_account, valid secret (regression) ---"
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

echo
if [ "$FAIL" -eq 0 ]; then
  echo "[PASS] Auth contract enforced: server derives user_id from X-User-Secret"
  exit 0
else
  echo "[VULNERABLE] $FAIL check(s) failed"
  exit 1
fi