#!/usr/bin/env bash
# Проверка контракта инициатора (T-01/T-02).
#
# ДО фикса (без X-User-Id):  API доверяет body.user_id -> [VULNERABLE], exit=1
# ПОСЛЕ фикса (с X-User-Id): несовпадение -> 403, совпадение -> 201 -> [PASS], exit=0
#
# Запуск:  ./scripts/check_auth.sh
# Код возврата: 0 = PASS (защищено), 1 = VULNERABLE (не защищено)

set -u

ORDER_API="http://localhost:8001"
PAYMENT_API="http://localhost:8002"
FAIL=0

pass() { echo "  [OK]         $1"; }
fail() { echo "  [VULNERABLE] $1"; FAIL=$((FAIL+1)); }

# HTTP-код ответа
http_code() {
  curl -s -o /dev/null -w "%{http_code}" "$@"
}

# Тело ответа
http_body() {
  curl -s "$@"
}

new_uuid() { python3 -c "import uuid; print(uuid.uuid4())"; }

echo "=== Auth contract check (T-01/T-02) ==="

# ------------------------------------------------------------
# Тест 1: POST /orders с X-User-Id: A, body.user_id: B
# Ожидание после фикса: 403. До фикса: 201 (заказ создан от имени B).
# ------------------------------------------------------------
echo "--- Test 1: POST /orders, X-User-Id(A) != body.user_id(B) ---"
USER_A=$(new_uuid)
USER_B=$(new_uuid)
CODE=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Id: $USER_A" \
  -d "{\"user_id\":\"$USER_B\",\"amount\":\"10.00\",\"description\":\"auth-test\"}")
echo "  HTTP $CODE"
if [ "$CODE" = "403" ]; then
  pass "POST /orders rejected (403) when X-User-Id != body.user_id"
elif [ "$CODE" = "201" ]; then
  fail "POST /orders accepted (201) with mismatched user_id — order created for another user"
else
  fail "POST /orders unexpected code $CODE (expected 403)"
fi

# ------------------------------------------------------------
# Тест 2: POST /orders без X-User-Id
# Ожидание после фикса: 401. До фикса: 201.
# ------------------------------------------------------------
echo "--- Test 2: POST /orders, no X-User-Id ---"
USER_C=$(new_uuid)
CODE=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"$USER_C\",\"amount\":\"10.00\",\"description\":\"auth-test\"}")
echo "  HTTP $CODE"
if [ "$CODE" = "401" ]; then
  pass "POST /orders rejected (401) without X-User-Id"
elif [ "$CODE" = "201" ]; then
  fail "POST /orders accepted (201) without X-User-Id"
else
  fail "POST /orders unexpected code $CODE (expected 401)"
fi

# ------------------------------------------------------------
# Тест 3: POST /payments/deposit_account с X-User-Id: A, body.user_id: B
# Ожидание после фикса: 403. До фикса: 200 (пополнен чужой счёт).
# ------------------------------------------------------------
echo "--- Test 3: POST /payments/deposit_account, X-User-Id(A) != body.user_id(B) ---"
USER_D=$(new_uuid)
USER_E=$(new_uuid)
# создаём счёт для E, чтобы deposit был не 404
http_body -X POST "$PAYMENT_API/payments/create_account" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"$USER_E\"}" >/dev/null
CODE=$(http_code -X POST "$PAYMENT_API/payments/deposit_account" \
  -H "Content-Type: application/json" \
  -H "X-User-Id: $USER_D" \
  -d "{\"user_id\":\"$USER_E\",\"amount\":\"50.00\"}")
echo "  HTTP $CODE"
if [ "$CODE" = "403" ]; then
  pass "POST /payments/deposit_account rejected (403) when X-User-Id != body.user_id"
elif [ "$CODE" = "200" ]; then
  fail "POST /payments/deposit_account accepted (200) with mismatched user_id — deposited to another user"
else
  fail "POST /payments/deposit_account unexpected code $CODE (expected 403)"
fi

# ------------------------------------------------------------
# Тест 4 (регрессионный): POST /orders с X-User-Id == body.user_id
# Ожидание после фикса: 201. До фикса: тоже 201 (но без проверки).
# ------------------------------------------------------------
echo "--- Test 4: POST /orders, X-User-Id == body.user_id (regression) ---"
USER_F=$(new_uuid)
CODE=$(http_code -X POST "$ORDER_API/orders" \
  -H "Content-Type: application/json" \
  -H "X-User-Id: $USER_F" \
  -d "{\"user_id\":\"$USER_F\",\"amount\":\"10.00\",\"description\":\"auth-test\"}")
echo "  HTTP $CODE"
if [ "$CODE" = "201" ]; then
  pass "POST /orders accepted (201) when X-User-Id == body.user_id"
else
  fail "POST /orders rejected ($CODE) when X-User-Id == body.user_id (regression!)"
fi

# ------------------------------------------------------------
# Тест 5 (регрессионный): POST /payments/deposit_account с X-User-Id == body.user_id
# Ожидание после фикса: 200.
# ------------------------------------------------------------
echo "--- Test 5: POST /payments/deposit_account, X-User-Id == body.user_id (regression) ---"
USER_G=$(new_uuid)
http_body -X POST "$PAYMENT_API/payments/create_account" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"$USER_G\"}" >/dev/null
CODE=$(http_code -X POST "$PAYMENT_API/payments/deposit_account" \
  -H "Content-Type: application/json" \
  -H "X-User-Id: $USER_G" \
  -d "{\"user_id\":\"$USER_G\",\"amount\":\"50.00\"}")
echo "  HTTP $CODE"
if [ "$CODE" = "200" ]; then
  pass "POST /payments/deposit_account accepted (200) when X-User-Id == body.user_id"
else
  fail "POST /payments/deposit_account rejected ($CODE) when X-User-Id == body.user_id (regression!)"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "[PASS] Auth contract enforced for all tested endpoints"
  exit 0
else
  echo "[VULNERABLE] $FAIL check(s) failed — API trusts body.user_id without verifying X-User-Id"
  exit 1
fi