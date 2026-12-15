"""ツールの定義と、外部サービス（架空の課題管理サービス・文書サービス）の呼び出し。"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

import auth
import credentials

UPSTREAM_URL = os.environ.get("UPSTREAM_URL", "http://upstream:9000").rstrip("/")

TOOLS = {
    "tracker_get_issue": {
        "service": "tracker",
        "description": "課題を1件読む",
        "inputSchema": {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]},
    },
    "tracker_search": {
        "service": "tracker",
        "description": "課題を一覧する（project を指定するとそのプロジェクトだけ）",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}},
    },
    "tracker_add_comment": {
        "service": "tracker",
        "description": "課題にコメントを書く",
        "inputSchema": {
            "type": "object",
            "properties": {"key": {"type": "string"}, "body": {"type": "string"}},
            "required": ["key", "body"],
        },
    },
    "docs_get_page": {
        "service": "docs",
        "description": "文書を1件読む",
        "inputSchema": {"type": "object", "properties": {"page_id": {"type": "integer"}}, "required": ["page_id"]},
    },
}


class ToolError(Exception):
    pass


def list_tools() -> list[dict]:
    return [{"name": n, "description": t["description"], "inputSchema": t["inputSchema"]} for n, t in TOOLS.items()]


def _upstream(method: str, path: str, token: str, payload: dict | None = None) -> tuple[int, object]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(UPSTREAM_URL + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except ValueError:
            return e.code, None


def _str_arg(args: dict, name: str) -> str:
    v = args.get(name)
    if not isinstance(v, str) or not v.strip() or len(v) > 2000:
        raise ToolError(f"invalid argument: {name}")
    return v.strip()


def call_tool(name: str, args: dict, identity: auth.RequestIdentity) -> tuple[dict, str]:
    """ツールを実行し、(結果, 使った資格情報の出どころ) を返す。"""
    spec = TOOLS.get(name)
    if spec is None:
        raise ToolError(f"unknown tool: {name}")
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")
    token, source = credentials.upstream_token(spec["service"], identity)

    if name == "tracker_get_issue":
        key = urllib.parse.quote(_str_arg(args, "key"), safe="")
        st, body = _upstream("GET", f"/tracker/api/issues/{key}", token)
    elif name == "tracker_search":
        project = args.get("project")
        qs = f"?project={urllib.parse.quote(project, safe='')}" if isinstance(project, str) and project else ""
        st, body = _upstream("GET", f"/tracker/api/search{qs}", token)
    elif name == "tracker_add_comment":
        key = urllib.parse.quote(_str_arg(args, "key"), safe="")
        st, body = _upstream("POST", f"/tracker/api/issues/{key}/comments", token, {"body": _str_arg(args, "body")})
    else:  # docs_get_page
        pid = args.get("page_id")
        if not isinstance(pid, int) or isinstance(pid, bool):
            raise ToolError("invalid argument: page_id")
        st, body = _upstream("GET", f"/docs/api/pages/{pid}", token)

    if st >= 400:
        raise ToolError(f"upstream returned HTTP {st}")
    return body, source
