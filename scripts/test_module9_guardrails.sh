#!/usr/bin/env bash
# Module 9 — Guardrails: end-to-end curl test suite
#
# Tests the full approve/reject lifecycle:
#   1. Write action triggers the approval gate (pending_approval=true)
#   2. GET /approvals lists the pending item
#   3. GET /approvals/{id} shows action details
#   4. POST /approvals/{id}/approve resumes graph and executes action
#   5. POST /approvals/{id}/reject resumes graph and cancels action
#   6. Duplicate approve returns 409 (idempotency guard)
#   7. Unknown ID returns 404
#
# Usage:
#   ./scripts/test_module9_guardrails.sh
#
# The server must be running:
#   uvicorn ea_agent.app.main:app --port 8000

set -e

BASE="http://localhost:8000"
PASS=0
FAIL=0

# ── helpers ──────────────────────────────────────────────────────────────────

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BOLD='\033[1m'
RESET='\033[0m'

header() { echo -e "\n${BOLD}${YELLOW}=== $1 ===${RESET}"; }
pass()   { echo -e "${GREEN}  ✓ PASS${RESET} — $1"; PASS=$((PASS+1)); }
fail()   { echo -e "${RED}  ✗ FAIL${RESET} — $1"; FAIL=$((FAIL+1)); }

check_field() {
  local label="$1" json="$2" field="$3" expected="$4"
  actual=$(echo "$json" | python3 -c "import sys,json; print(json.load(sys.stdin).get('$field',''))" 2>/dev/null)
  if [ "$actual" = "$expected" ]; then
    pass "$label (got '$actual')"
  else
    fail "$label (expected '$expected', got '$actual')"
    echo "    Full response: $json" | python3 -m json.tool 2>/dev/null || echo "    $json"
  fi
}

check_contains() {
  local label="$1" json="$2" field="$3" needle="$4"
  actual=$(echo "$json" | python3 -c "import sys,json; print(json.load(sys.stdin).get('$field',''))" 2>/dev/null)
  if echo "$actual" | grep -qi "$needle"; then
    pass "$label (field '$field' contains '$needle')"
  else
    fail "$label (field '$field' does not contain '$needle'; got '$actual')"
  fi
}

check_http() {
  local label="$1" code="$2" expected="$3"
  if [ "$code" = "$expected" ]; then
    pass "$label (HTTP $code)"
  else
    fail "$label (expected HTTP $expected, got HTTP $code)"
  fi
}

check_is_not_empty() {
  local label="$1" value="$2"
  if [ -n "$value" ] && [ "$value" != "None" ] && [ "$value" != "null" ]; then
    pass "$label (value present: '$value')"
  else
    fail "$label (was empty or null)"
  fi
}

# ── 0. Health check ──────────────────────────────────────────────────────────

header "0. Server health check"
HEALTH=$(curl -s "$BASE/health")
check_field "Server is up" "$HEALTH" "status" "ok"

# ── 1. Trigger approval gate ─────────────────────────────────────────────────

header "1. Write action triggers the approval gate"
THREAD="module9-test-$$"
echo "  Thread ID: $THREAD"

STEP1=$(curl -s -X POST "$BASE/agent/run" \
  -H "Content-Type: application/json" \
  -d "{\"message\": \"Send a Telegram message saying: Good morning, your AI briefing is ready.\", \"thread_id\": \"$THREAD\"}")

echo "  Response:"
echo "$STEP1" | python3 -m json.tool 2>/dev/null || echo "  $STEP1"

check_field    "pending_approval is true"   "$STEP1" "pending_approval" "True"
check_field    "thread_id echoed back"      "$STEP1" "thread_id"        "$THREAD"
check_contains "reply mentions approval"    "$STEP1" "reply"            "approval"

APPROVAL_ID=$(echo "$STEP1" | python3 -c "import sys,json; print(json.load(sys.stdin).get('approval_id') or '')" 2>/dev/null)
check_is_not_empty "approval_id is returned" "$APPROVAL_ID"

# ── 2. List pending approvals ─────────────────────────────────────────────────

header "2. GET /approvals — list pending approvals"
STEP2=$(curl -s "$BASE/approvals")

echo "  Response (first item):"
echo "$STEP2" | python3 -c "
import sys, json
items = json.load(sys.stdin)
print(f'  Total pending: {len(items)}')
match = [i for i in items if i.get('id') == '$APPROVAL_ID']
if match:
    import json as j
    print(j.dumps(match[0], indent=4))
" 2>/dev/null

LIST_HAS=$(echo "$STEP2" | python3 -c "
import sys,json
items = json.load(sys.stdin)
ids = [i['id'] for i in items]
print('True' if '$APPROVAL_ID' in ids else 'False')
" 2>/dev/null)
check_field "Our approval is in the list" "{\"found\": $LIST_HAS}" "found" "True"

# ── 3. Inspect individual approval ───────────────────────────────────────────

header "3. GET /approvals/{id} — inspect approval details"
STEP3=$(curl -s "$BASE/approvals/$APPROVAL_ID")

echo "  Response:"
echo "$STEP3" | python3 -m json.tool 2>/dev/null

check_field    "id matches"           "$STEP3" "id"          "$APPROVAL_ID"
check_field    "thread_id matches"    "$STEP3" "thread_id"   "$THREAD"
check_field    "status is pending"    "$STEP3" "status"      "pending"
check_field    "action_type correct"  "$STEP3" "action_type" "send_telegram"
check_contains "details has preview"  "$STEP3" "description" "Telegram"

# ── 4. Approve — resume graph and execute action ──────────────────────────────

header "4. POST /approvals/{id}/approve — approve and resume"
STEP4=$(curl -s -X POST "$BASE/approvals/$APPROVAL_ID/approve")

echo "  Response:"
echo "$STEP4" | python3 -m json.tool 2>/dev/null

check_field    "status is approved"           "$STEP4" "status"          "approved"
check_field    "approval_id echoed back"      "$STEP4" "approval_id"     "$APPROVAL_ID"
check_field    "no further pending approval"  "$STEP4" "pending_approval" "False"
check_contains "reply confirms delivery"      "$STEP4" "reply"           "sent"

# ── 5. Reject flow ───────────────────────────────────────────────────────────

header "5. Reject flow — trigger new approval then reject it"
THREAD2="module9-reject-$$"
STEP5A=$(curl -s -X POST "$BASE/agent/run" \
  -H "Content-Type: application/json" \
  -d "{\"message\": \"Send a Telegram message saying: This message should be rejected.\", \"thread_id\": \"$THREAD2\"}")

APPROVAL_ID2=$(echo "$STEP5A" | python3 -c "import sys,json; print(json.load(sys.stdin).get('approval_id') or '')" 2>/dev/null)
PENDING2=$(echo "$STEP5A" | python3 -c "import sys,json; print(json.load(sys.stdin).get('pending_approval',''))" 2>/dev/null)
check_field "new write action also triggers gate" "{\"pending_approval\": $PENDING2}" "pending_approval" "True"
check_is_not_empty "second approval_id returned" "$APPROVAL_ID2"

STEP5B=$(curl -s -X POST "$BASE/approvals/$APPROVAL_ID2/reject")

echo "  Reject response:"
echo "$STEP5B" | python3 -m json.tool 2>/dev/null

check_field    "status is rejected"          "$STEP5B" "status"          "rejected"
check_field    "no further pending approval" "$STEP5B" "pending_approval" "False"
check_contains "reply confirms cancellation" "$STEP5B" "reply"           "not sent"

# ── 6. Idempotency guard — cannot approve twice ───────────────────────────────

header "6. Idempotency guard — cannot act on an already-resolved approval"
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/approvals/$APPROVAL_ID/approve")
check_http "Approve already-approved → 409 Conflict" "$HTTP_CODE" "409"

HTTP_CODE2=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/approvals/$APPROVAL_ID2/reject")
check_http "Reject already-rejected → 409 Conflict" "$HTTP_CODE2" "409"

# ── 7. Not found ──────────────────────────────────────────────────────────────

header "7. Not found — unknown approval ID"
HTTP_CODE3=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/approvals/does-not-exist-abc-123")
check_http "GET unknown ID → 404 Not Found" "$HTTP_CODE3" "404"

HTTP_CODE4=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/approvals/does-not-exist-abc-123/approve")
check_http "POST approve unknown ID → 404 Not Found" "$HTTP_CODE4" "404"

# ── Summary ───────────────────────────────────────────────────────────────────

echo ""
echo -e "${BOLD}═══════════════════════════════════${RESET}"
echo -e "${BOLD}  Results: ${GREEN}$PASS passed${RESET}, ${RED}$FAIL failed${RESET}"
echo -e "${BOLD}═══════════════════════════════════${RESET}"

[ "$FAIL" -eq 0 ] && exit 0 || exit 1
