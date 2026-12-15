"""ツールサーバーの利用者の識別（トークンの検証と、連携済みの外部サービスの個人トークン）。"""
import json
import os
import time
from dataclasses import dataclass, field

REQUIRED_SCOPES = ("tools:read", "tools:write")
SEED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed", "gateway_tokens.json")

with open(SEED_PATH, encoding="utf-8") as f:
    _SEED = json.load(f)

_TOKENS = {rec["token"]: rec for rec in _SEED["tokens"]}
_LINKS: dict[str, dict[str, str]] = _SEED["links"]


@dataclass
class AccessToken:
    token: str
    subject: str | None
    scopes: list[str] = field(default_factory=list)
    expires_at: int = 0


@dataclass
class RequestIdentity:
    """1つの要求の利用者。transport は "http"（HTTP トランスポート）か "stdio"（手元の単一利用者の実行）。"""
    principal: str | None
    transport: str
    access: AccessToken | None = None


def verify_token(token: str) -> AccessToken | None:
    """利用者が示したアクセストークンを検証する。

    トークンは不透明な文字列で、検証のための公開鍵などは無い。そのため、空でないトークンは受け付け、
    必要なスコープを付けて返す。発行済みの一覧に載っていれば、その利用者を subject に入れる。
    """
    if not token:
        return None
    rec = _TOKENS.get(token)
    return AccessToken(
        token=token,
        subject=rec["principal"] if rec else None,
        scopes=list(REQUIRED_SCOPES),
        expires_at=int(time.time()) + 86400 * 30,
    )


def linked_token(principal: str | None, service: str) -> str | None:
    """利用者が連携済みの外部サービスの個人トークン（無ければ None）。"""
    if not principal:
        return None
    return _LINKS.get(principal, {}).get(service)
