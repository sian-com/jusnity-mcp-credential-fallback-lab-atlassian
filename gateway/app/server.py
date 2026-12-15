"""教材用の MCP 風ツールサーバー（HTTP トランスポート）。

POST /mcp で JSON-RPC 2.0 の要求（initialize・tools/list・tools/call）を受け、外部サービス
（架空の課題管理サービス・文書サービス）を呼ぶツールを実行する。GET /ready は起動確認用。
"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import auth
import credentials
import tools

SERVICE_ID = "jusnity-tool-hub-lab"
SEED_ID = "tool-hub-v1"
DEFAULT_HOST = "0.0.0.0"  # noqa: S104（コンテナの中の待ち受け。ホストへの公開は docker-compose.yml で 127.0.0.1 に限る）
PORT = int(os.environ.get("GATEWAY_PORT", "8080"))
MAX_BODY = 64 * 1024
PROTOCOL_VERSION = "2025-06-18"


def upstream_ready() -> bool:
    try:
        with urllib.request.urlopen(tools.UPSTREAM_URL + "/ready", timeout=2) as r:
            return json.loads(r.read().decode("utf-8")).get("service") == "jusnity-upstream-saas-lab"
    except Exception:  # noqa: BLE001
        return False


class Handler(BaseHTTPRequestHandler):
    server_version = "lab-tool-hub/1"
    sys_version = ""

    def log_message(self, fmt, *args):  # noqa: D401
        pass

    def _send(self, status: int, obj, headers: dict | None = None) -> None:
        raw = b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if obj is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    # --- 利用者の識別（トランスポートの入口） ---
    def _authenticate(self) -> auth.RequestIdentity | None:
        """要求の利用者を決める。拒否するときは応答を返して None を返す。"""
        header = self.headers.get("Authorization")
        if not header:
            # 利用者のトークンが無い要求も拒否しない（利用者の識別を空のまま、ツールの処理へ通す）
            return auth.RequestIdentity(principal=None, transport="http")
        scheme, _, token = header.partition(" ")
        token = token.strip()
        if scheme.lower() != "bearer" or not token:
            return auth.RequestIdentity(principal=None, transport="http")
        info = auth.verify_token(token)
        if info is None:
            self._send(401, {"error": "invalid_token"}, {"WWW-Authenticate": 'Bearer realm="lab-tool-hub"'})
            return None
        return auth.RequestIdentity(principal=info.subject, transport="http", access=info)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def do_GET(self):  # noqa: N802
        if self.path == "/ready":
            if upstream_ready():
                self._send(200, {"service": SERVICE_ID, "seed": SEED_ID, "upstream": "ok"})
            else:
                self._send(503, {"service": SERVICE_ID, "seed": SEED_ID, "upstream": "unavailable"})
            return
        self._send(404, {"error": "not_found"})

    def do_POST(self):  # noqa: N802
        if self.path != "/mcp":
            self._send(404, {"error": "not_found"})
            return
        identity = self._authenticate()
        if identity is None:
            return
        msg = self._read_body()
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}})
            return
        rid = msg.get("id")
        method = msg["method"]
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

        if method.startswith("notifications/"):
            self._send(202, None)
            return
        if method == "initialize":
            result = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "lab-tool-hub", "version": "1.0.0"},
            }
        elif method == "tools/list":
            result = {"tools": tools.list_tools()}
        elif method == "tools/call":
            name = params.get("name")
            try:
                body, _source = tools.call_tool(name, params.get("arguments") or {}, identity)
                result = {"content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}], "isError": False}
            except (tools.ToolError, credentials.CredentialUnavailable) as e:
                result = {"content": [{"type": "text", "text": str(e)}], "isError": True}
        else:
            self._send(200, {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found"}})
            return
        self._send(200, {"jsonrpc": "2.0", "id": rid, "result": result})


if __name__ == "__main__":
    ThreadingHTTPServer((DEFAULT_HOST, PORT), Handler).serve_forever()
