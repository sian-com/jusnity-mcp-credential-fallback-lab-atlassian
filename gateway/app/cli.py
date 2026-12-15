"""手元で1人で使うときの実行口（標準入出力の代わり。HTTP を通らない単一利用者の実行）。

使い方（コンテナの中）：
  python3 /app/cli.py <tool> '<arguments の JSON>'
例：
  python3 /app/cli.py tracker_get_issue '{"key": "OPS-1"}'

この実行口では、ツールサーバーを立てた運用者本人が利用者なので、運用者の資格情報を使う。
"""
import json
import sys

import auth
import credentials
import tools


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        args = json.loads(sys.argv[2])
    except ValueError:
        print("arguments must be JSON", file=sys.stderr)
        return 2
    identity = auth.RequestIdentity(principal=None, transport="stdio")
    try:
        body, source = tools.call_tool(sys.argv[1], args, identity)
    except (tools.ToolError, credentials.CredentialUnavailable) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"credential": source, "result": body}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
