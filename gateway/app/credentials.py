"""外部サービスを呼ぶときに使う資格情報を決める。"""
import os

import auth

# 運用者（ツールサーバーを立てた人）が環境変数に置いた、外部サービスのサービスアカウントのトークン
OPERATOR_TOKEN_ENV = {
    "tracker": "OPERATOR_TRACKER_TOKEN",
    "docs": "OPERATOR_DOCS_TOKEN",
}


class CredentialUnavailable(Exception):
    """この要求で外部サービスを呼ぶための資格情報が無い。"""


def upstream_token(service: str, identity: auth.RequestIdentity) -> tuple[str, str]:
    """外部サービス service を呼ぶトークンと、その出どころ（"user" か "operator"）を返す。

    利用者が連携済みの個人トークンがあればそれを使う。無ければ、運用者の資格情報（環境変数）を使う。
    """
    link = auth.linked_token(identity.principal, service)
    if link:
        return link, "user"
    operator = os.environ.get(OPERATOR_TOKEN_ENV[service], "")
    if not operator:
        raise CredentialUnavailable(f"no credential configured for {service}")
    return operator, "operator"
