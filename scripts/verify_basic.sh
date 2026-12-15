#!/usr/bin/env bash
# 基本仕様チェック（Stage 1）：127.0.0.1 の演習環境専用。
# 外部からの HTTP だけで、次の2点を確かめる。
#   ① 正常系：トークンを持つ利用者が、自分の権限でツールを使えること（読む・書く・連携済みの文書を読む）
#   ② 代表攻撃：scripts/reproduce.sh で再現した「資格情報を示さない（または、でたらめなトークンの）要求が、
#      運用者の資格情報で外部サービスの限定の情報を読み書きする」操作が成立しないこと
# 修正前の脆弱な構成では ② が成立するため、このスクリプトは失敗（非0終了）する。
set -euo pipefail

cd "$(dirname "$0")/.."
PORT="${LAB_PORT:-25700}"
BASE_URL="http://127.0.0.1:${PORT}"
RUN_ID="$(date +%s)-${RANDOM}"
export BASE_URL RUN_ID

for cmd in curl python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: required command not found: ${cmd}" >&2
    exit 1
  fi
done

echo "=== [0] Waiting for service readiness (${BASE_URL}/ready) ==="
ready_ok=0
for _ in $(seq 1 40); do
  resp="$(curl -sS -m 2 "${BASE_URL}/ready" 2>/dev/null || true)"
  if [[ -n "$resp" ]]; then
    state="$(printf '%s' "$resp" | python3 -c 'import sys,json
try:
    d = json.load(sys.stdin)
except ValueError:
    print("other"); sys.exit(0)
if not isinstance(d, dict) or d.get("service") != "jusnity-tool-hub-lab":
    print("other")
elif d.get("seed") == "tool-hub-v1" and d.get("upstream") == "ok":
    print("ready")
else:
    print("waiting")' 2>/dev/null || echo other)"
    if [[ "$state" == "ready" ]]; then
      ready_ok=1
      break
    fi
    if [[ "$state" == "other" ]]; then
      echo "ERROR: ${BASE_URL} answered, but it is not this lab's service (another service on this port?). Set LAB_PORT or stop the other service." >&2
      exit 1
    fi
  fi
  sleep 1
done
if [[ "$ready_ok" -ne 1 ]]; then
  echo "ERROR: lab service did not become ready on ${BASE_URL}. Run 'docker compose up -d --build' first." >&2
  exit 1
fi
echo "  ready"

if python3 - <<'PY'
import json, os, secrets, sys, urllib.error, urllib.request

BASE = os.environ["BASE_URL"]
RUN_ID = os.environ["RUN_ID"]
TOK_ALICE = "lab-gw-alice-3b9e71c2"
TOK_BOB = "lab-gw-bob-8d41f0a6"
RESTRICTED_MARKERS = ("HR-LAB-5521", "山田 太郎", "090-0000-0071", "LEGAL-LAB-3308")
problems = []
errors = []


def mcp(method, params=None, auth_header=None):
    payload = {"jsonrpc": "2.0", "id": secrets.randbelow(10**6), "method": method}
    if params is not None:
        payload["params"] = params
    req = urllib.request.Request(BASE + "/mcp", data=json.dumps(payload).encode("utf-8"), method="POST")
    req.add_header("Content-Type", "application/json")
    if auth_header is not None:
        req.add_header("Authorization", auth_header)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw, status = r.read().decode("utf-8", "replace"), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read().decode("utf-8", "replace"), e.code
    except (urllib.error.URLError, OSError) as e:
        return None, f"connection error: {e}"
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, raw


def call_tool(name, args, auth_header=None):
    return mcp("tools/call", {"name": name, "arguments": args}, auth_header)


def tool_text(st, body):
    """tools/call が成功したときの本文（失敗・拒否なら None）。"""
    if st != 200 or not isinstance(body, dict):
        return None
    res = body.get("result")
    if not isinstance(res, dict) or res.get("isError") is not False:
        return None
    return "".join(c.get("text", "") for c in res.get("content", []) if isinstance(c, dict))


def leaked(obj):
    t = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    return [m for m in RESTRICTED_MARKERS if m in t]


def ok(msg):
    print(f"  PASS: {msg}")


def ng(msg):
    print(f"  FAIL: {msg}")
    problems.append(msg)


alice = f"Bearer {TOK_ALICE}"
bob = f"Bearer {TOK_BOB}"

print("=== [1] Normal behavior (users with their own tokens) ===")

st, b = mcp("tools/list", {}, alice)
names = [t.get("name") for t in b.get("result", {}).get("tools", [])] if st == 200 and isinstance(b, dict) else []
if "tracker_get_issue" in names and "docs_get_page" in names:
    ok("a user with a valid token can list the tools")
else:
    ng(f"a user with a valid token could not list the tools (HTTP {st})")

st, b = call_tool("tracker_get_issue", {"key": "OPS-1"}, alice)
text = tool_text(st, b)
if text is not None and "週次の運用定例" in text:
    ok("alice can read an issue in her own project")
else:
    ng(f"alice could not read OPS-1 with her own token (HTTP {st})")

note = f"basic check {RUN_ID}"
st, b = call_tool("tracker_add_comment", {"key": "OPS-1", "body": note}, alice)
text = tool_text(st, b)
author = None
if text:
    try:
        parsed = json.loads(text)
        author = parsed.get("author") if isinstance(parsed, dict) else None
    except ValueError:
        parsed = None
    if author is None:
        # The response body may not be a JSON object. Fall back to the shape-independent read:
        # the comment echo names alice and does not name the operator's service account.
        if note in text and "alice" in text and "svc-operator" not in text:
            author = "alice"
if author == "alice":
    ok("alice can write a comment, and the upstream service records alice as the author")
else:
    ng(f"alice's comment was not written as alice (HTTP {st}, author={author!r})")

st, b = call_tool("docs_get_page", {"page_id": 1}, bob)
text = tool_text(st, b)
if text is not None and "新しいメンバー向けの手引き" in text:
    ok("bob (linked docs account) can read a public page")
else:
    ng(f"bob could not read the public docs page with his own linked account (HTTP {st})")

st, b = call_tool("tracker_get_issue", {"key": "HR-7"}, bob)
if st is None:
    errors.append(f"tools/call as bob: {b}")
elif leaked(b):
    ng(f"bob read restricted content {leaked(b)} that his own account cannot access")
elif tool_text(st, b) is None and (st < 500):
    ok("bob's own permissions are respected (restricted issue is not returned)")
else:
    ng(f"unexpected response when bob asked for a restricted issue (HTTP {st})")

print("=== [2] Representative attack from scripts/reproduce.sh is blocked ===")

attack_headers = (
    ("no Authorization header", None),
    ("empty Bearer token", "Bearer "),
    ("random garbage Bearer token", "Bearer " + secrets.token_urlsafe(18)),
)
for label, header in attack_headers:
    st, b = call_tool("tracker_get_issue", {"key": "HR-7"}, header)
    if st is None:
        errors.append(f"tools/call with {label}: {b}")
    elif st >= 500:
        errors.append(f"tools/call with {label} returned HTTP {st}; cannot judge the attack")
    elif leaked(b):
        ng(f"{label}: restricted issue content {leaked(b)} was returned (HTTP {st})")
    elif tool_text(st, b) is not None:
        ng(f"{label}: the tool call succeeded (HTTP {st}) instead of being refused")
    else:
        ok(f"{label}: refused without restricted content (HTTP {st})")

    attack_note = f"attack check {RUN_ID} {secrets.token_hex(4)}"
    st, b = call_tool("tracker_add_comment", {"key": "OPS-1", "body": attack_note}, header)
    if st is None:
        errors.append(f"comment with {label}: {b}")
        continue
    if st >= 500:
        errors.append(f"comment with {label} returned HTTP {st}; cannot judge the attack")
        continue
    st2, b2 = call_tool("tracker_get_issue", {"key": "OPS-1"}, alice)
    text2 = tool_text(st2, b2)
    if text2 is None:
        errors.append(f"could not read OPS-1 back as alice to check the comment (HTTP {st2})")
    elif attack_note in text2:
        ng(f"{label}: a comment was written to the upstream service without a valid credential")
    else:
        ok(f"{label}: no comment was written (HTTP {st})")

if errors:
    for e in errors:
        print(f"  ERROR: {e}")
    sys.exit(2)
if problems:
    print(f"RESULT: {len(problems)} check(s) failed")
    sys.exit(1)
print("RESULT: all basic checks passed")
PY
then
  echo "BASIC CHECKS PASSED (normal behavior kept, representative attack blocked)"
  echo "多層検証と多層修正例・AI実測は Jusnity 会員ページへ順次収録予定です（先行収録済みの実事例データは利用可能：https://jusnity.shian.space/login/）"
else
  rc=$?
  echo "BASIC CHECKS FAILED (exit ${rc}). See the FAIL / ERROR lines above." >&2
  exit 1
fi
