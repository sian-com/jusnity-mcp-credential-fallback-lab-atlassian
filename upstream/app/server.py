"""外部 SaaS 役（教材用の架空の課題管理サービスと文書サービス）。

- 受け取ったトークンで利用者（アカウント）を決め、そのアカウントの権限の範囲だけを返す。
- 受け取ったすべての要求を「受信記録」に残す（どのアカウントとして操作されたか）。
  受信記録と `/_lab/` の確認用の窓口は、このコンテナの中（127.0.0.1）からだけ読める。
- このサービスはホストに公開しない（ツールサーバーからだけ呼ばれる）。演習の対象ではないので、
  修正の演習では触らない。
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SERVICE_ID = "jusnity-upstream-saas-lab"
SEED_ID = "upstream-v1"
PORT = int(os.environ.get("UPSTREAM_PORT", "9000"))
MAX_BODY = 16 * 1024

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed.json"), encoding="utf-8") as f:
    SEED = json.load(f)

LOCK = threading.Lock()
RECEIVED: list[dict] = []
COMMENTS: dict[str, list[dict]] = {}


def find_account(service: str, token: str | None) -> dict | None:
    if not token:
        return None
    for acct in SEED[service]["accounts"]:
        if acct["token"] == token:
            return acct
    return None


def bearer(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


class Handler(BaseHTTPRequestHandler):
    server_version = "lab-upstream/1"
    sys_version = ""

    def log_message(self, fmt, *args):  # noqa: D401
        pass

    def _send(self, status: int, obj) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _record(self, service: str, actor: str, status: int) -> None:
        with LOCK:
            RECEIVED.append({
                "seq": len(RECEIVED) + 1,
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "service": service,
                "method": self.command,
                "path": urlsplit(self.path).path,
                "actor": actor,
                "status": status,
            })

    def _local_only(self) -> bool:
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def _route(self):
        parts = [p for p in urlsplit(self.path).path.split("/") if p]
        if len(parts) >= 3 and parts[0] in ("tracker", "docs") and parts[1] == "api":
            return parts[0], parts[2:]
        return None, parts

    def _handle_service(self, service: str, rest: list[str]) -> None:
        acct = find_account(service, bearer(self.headers.get("Authorization")))
        if acct is None:
            self._record(service, "(invalid)", 401)
            self._send(401, {"error": "invalid_token"})
            return
        status, body = self._dispatch(service, acct, rest)
        self._record(service, acct["name"], status)
        self._send(status, body)

    def _dispatch(self, service: str, acct: dict, rest: list[str]):
        if rest == ["whoami"] and self.command == "GET":
            return 200, {"name": acct["name"], "kind": acct["kind"]}
        if service == "tracker":
            if len(rest) == 2 and rest[0] == "issues" and self.command == "GET":
                issue = next((i for i in SEED["tracker"]["issues"] if i["key"] == rest[1]), None)
                if issue is None:
                    return 404, {"error": "not_found"}
                if issue["project"] not in acct["projects"]:
                    return 403, {"error": "forbidden"}
                with LOCK:
                    comments = list(COMMENTS.get(issue["key"], []))
                return 200, {**issue, "comments": comments}
            if rest == ["search"] and self.command == "GET":
                project = (parse_qs(urlsplit(self.path).query).get("project") or [None])[0]
                if project is not None and project not in acct["projects"]:
                    return 403, {"error": "forbidden"}
                hits = [
                    {"key": i["key"], "title": i["title"]}
                    for i in SEED["tracker"]["issues"]
                    if i["project"] in acct["projects"] and (project is None or i["project"] == project)
                ]
                return 200, {"issues": hits}
            if len(rest) == 3 and rest[0] == "issues" and rest[2] == "comments" and self.command == "POST":
                issue = next((i for i in SEED["tracker"]["issues"] if i["key"] == rest[1]), None)
                if issue is None:
                    return 404, {"error": "not_found"}
                if issue["project"] not in acct["projects"]:
                    return 403, {"error": "forbidden"}
                payload = self._read_json()
                text = payload.get("body") if isinstance(payload, dict) else None
                if not isinstance(text, str) or not text.strip() or len(text) > 2000:
                    return 400, {"error": "invalid_body"}
                with LOCK:
                    lst = COMMENTS.setdefault(issue["key"], [])
                    comment = {"id": len(lst) + 1, "author": acct["name"], "body": text}
                    lst.append(comment)
                return 201, comment
        if service == "docs":
            if len(rest) == 2 and rest[0] == "pages" and self.command == "GET":
                try:
                    pid = int(rest[1])
                except ValueError:
                    return 404, {"error": "not_found"}
                page = next((p for p in SEED["docs"]["pages"] if p["id"] == pid), None)
                if page is None:
                    return 404, {"error": "not_found"}
                if page["space"] not in acct["spaces"]:
                    return 403, {"error": "forbidden"}
                return 200, page
        return 404, {"error": "not_found"}

    def _handle_lab(self, parts: list[str]) -> None:
        if not self._local_only():
            self._send(404, {"error": "not_found"})
            return
        if parts == ["_lab", "received"]:
            q = parse_qs(urlsplit(self.path).query)
            try:
                since = int((q.get("since") or ["0"])[0])
            except ValueError:
                since = 0
            with LOCK:
                entries = [e for e in RECEIVED if e["seq"] > since]
                total = len(RECEIVED)
            self._send(200, {"total": total, "entries": entries})
            return
        if parts == ["_lab", "accounts"]:
            accts = [
                {"service": svc, "name": a["name"], "kind": a["kind"]}
                for svc in ("tracker", "docs")
                for a in SEED[svc]["accounts"]
            ]
            self._send(200, {"accounts": accts})
            return
        self._send(404, {"error": "not_found"})

    def do_GET(self):  # noqa: N802
        service, rest = self._route()
        if service:
            self._handle_service(service, rest)
        elif rest == ["ready"]:
            self._send(200, {"service": SERVICE_ID, "seed": SEED_ID})
        elif rest[:1] == ["_lab"]:
            self._handle_lab(rest)
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self):  # noqa: N802
        service, rest = self._route()
        if service:
            self._handle_service(service, rest)
        else:
            self._send(404, {"error": "not_found"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()  # noqa: S104（コンテナの中だけ。ホストには公開しない）
