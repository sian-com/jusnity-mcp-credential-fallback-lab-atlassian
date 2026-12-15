# jusnity-mcp-credential-fallback-lab-atlassian

OSS の MCP サーバー `mcp-atlassian`（PyPI パッケージ。開発元は個人のアカウント `sooperset` で、Atlassian 社の公式製品ではありません）の脆弱性 [GHSA-wrhw-j3f9-8vc6](https://github.com/sooperset/mcp-atlassian/security/advisories/GHSA-wrhw-j3f9-8vc6)（CVE-2026-77244）で公表された構造を、ローカル環境（`127.0.0.1`）だけで再現・修正演習できる非公式の学習用リポジトリです。公表された構造は、**HTTP トランスポートが利用者の身元を確かめないまま要求を受け付け、利用者の資格情報が無いと、運用者（サーバーを立てた人）が環境変数に置いた外部サービスの資格情報で処理していた**というものです。CVE の説明文は "A network client that can reach the MCP endpoint can invoke Atlassian tools as the operator, including read and write operations available to that account." と述べています。

解説記事（公式発表の整理・多層対策・AIエージェント修正実測）：[MCP サーバーの運用者資格情報へのフォールバック｜Docker公開ラボ（Jusnity）](https://jusnity.shian.space/blog/mcp-credential-fallback-lab-atlassian/)

> **重要な注意・利用境界（必ず確認してください）**
>
> - 本教材は株式会社志庵（Jusnity）が作成した**非公式の架空データ教材**です。`mcp-atlassian` の開発元、Atlassian 社のいずれとも提携・認定・公式の関係はありません。`mcp-atlassian` のコードは写しておらず、教材用に自作した最小のツールサーバーと外部サービス役（どちらも Python の標準ライブラリだけ）で構造を再現しています。
> - 本件は **OSS 製品の脆弱性の公表**で、特定の企業が侵害された事案ではありません。公表資料（アドバイザリ・CVE レコード・NVD）に、悪用や被害の発生の記載はありません。また、脆弱性があったのは `mcp-atlassian` で、Atlassian 社の製品（Jira・Confluence）ではありません。
> - 公式発表に記載が無い実装の詳細は推測せず、教材用に創作した最小構成で置き換えています。製品の環境変数名・ツール名・API の形は使っていません（このラボの外部サービスは架空の「課題管理サービス」と「文書サービス」です）。ただし、公表された記述にある振る舞いは、その記述どおりに再現しています（トークンの検証器が付ける `86400 * 30` 秒の有効期限と、待ち受けの既定 `0.0.0.0`）。`verify_token()` のように、一般的な関数名が製品と重なる箇所もあります。
> - 第三者が管理するシステムや、実在の MCP サーバー・SaaS の環境へ検証スクリプトや特殊なリクエストを実行しないでください。実在する個人情報・社内文書・認証情報（実在のサービスの API トークンなど）を投入しないでください。
> - 教材用のデモ資格情報（固定トークン）を含む意図的な脆弱環境です。インターネットへ公開したり、本番・社内システムへ流用したりしないでください。
> - **隔離条件**：共有ネットワーク（社内LAN・公衆Wi-Fiなど）に接続された端末で実行する場合は **Docker Engine 28.0.0 以降**を推奨します（28.0.0 未満では、`127.0.0.1` にバインドした公開ポートへ同じ L2 セグメントの他端末から到達できる場合があるため、旧版では隔離された演習環境でのみ実行してください）。起動中は不審な外部サイトをブラウザで閲覧しないでください。演習を終えたら必ず `docker compose down -v` でコンテナとボリュームを削除してください。

## 公式発表（一次資料）

| 資料 | 発行元 | 日付（UTC） |
|---|---|---|
| [Security Advisory GHSA-wrhw-j3f9-8vc6](https://github.com/sooperset/mcp-atlassian/security/advisories/GHSA-wrhw-j3f9-8vc6) | `sooperset/mcp-atlassian`（開発元のリポジトリ） | 2026年7月10日 |
| [修正版 v0.22.0 のリリースノート](https://github.com/sooperset/mcp-atlassian/releases/tag/v0.22.0) | 同上 | 2026年7月10日 |
| [修正コミット b041733](https://github.com/sooperset/mcp-atlassian/commit/b041733473f95119dd539542a43c280737a8e460)（[PR #1448](https://github.com/sooperset/mcp-atlassian/pull/1448)） | 同上 | 2026年7月10日 |
| [GitHub Advisory Database の GHSA-wrhw-j3f9-8vc6](https://github.com/advisories/GHSA-wrhw-j3f9-8vc6) | GitHub | 2026年9月22日 |
| [CVE-2026-77244](https://www.cve.org/CVERecord?id=CVE-2026-77244)（[NVD](https://nvd.nist.gov/vuln/detail/CVE-2026-77244)） | CVE Program（採番は GitHub）、NIST NVD | 2026年9月22日 |

修正版 0.22.0 と開発元のアドバイザリが2026年7月10日に公開され、CVE・NVD・GitHub Advisory Database への掲載は2026年9月22日です。影響を受ける版は `< 0.22.0`、修正版は `0.22.0`、アドバイザリの深刻度は critical（CVSS 3.1 の基本値 10.0）です。対策は修正版以降へのアップデートです。

## 公開している内容（演習用）

このリポジトリで公開しているのは `main` ブランチだけです。解答は含みません。

| 含まれるもの | 中身 | 用途 |
|---|---|---|
| 脆弱な構成（`gateway/`・`upstream/`・`docker-compose.yml`） | 欠陥を意図的に残した教材用の最小ツールサーバーと、外部サービス役 | 人またはAIエージェントによる多層修正の練習 |
| `./scripts/reproduce.sh` | 欠陥の再現スクリプト | 修正前の構成で、4つの観点の欠陥が実際に起きることの確認 |
| `./scripts/verify_basic.sh` | 基本仕様チェック | HTTP の正常系が壊れていないことと、代表的な攻撃（`reproduce.sh` で再現する、資格情報を示さない要求・でたらめな Bearer トークンからの読み書き）が遮断されることの確認 |

`./scripts/verify_basic.sh` は、初期状態の `main` では代表的な攻撃が通るため**失敗（非0終了）します**。修正後に、正常系を保ったまま代表的な攻撃を遮断できていれば成功します。基本仕様チェックは HTTP から見たこの2点だけを確かめるもので、4つの観点すべての修正を確かめるものではありません。手元の実行口（`gateway/app/cli.py`）が従来どおり動くことも確かめません。たとえば運用者のトークンを `docker-compose.yml` から消すだけでも成功しますが、それは課題の修正ではありません（`cli.py` が動かなくなり、層1・層3も残ります）。

**多層の模範解答の差分（`.patch`）と、AIエージェントによる修正の比較の詳細は [Jusnity 会員ページ](https://jusnity.shian.space/login/)へ順次収録予定です（先行収録済みの実事例データは利用可能）。**

構造と実測の概要・1層目の修正は[解説記事](https://jusnity.shian.space/blog/mcp-credential-fallback-lab-atlassian/)にまとめています。

## 構成図（`main` ブランチ）

```text
[MCP クライアント役（curl / scripts）]
   │  ホスト公開は 127.0.0.1:25700 のみ
   ▼
[gateway：教材用のツールサーバー :8080]  POST /mcp（JSON-RPC 2.0：initialize / tools/list / tools/call）
   ・_authenticate()：Authorization ヘッダーが無い要求も拒否せず、利用者を空のまま通す（層1の欠陥）
   ・auth.verify_token()：空でないトークンなら何でも受け付け、30日の有効期限を付ける（層3の欠陥）
   ・credentials.upstream_token()：利用者の連携済みトークンが無ければ、運用者の環境変数のトークンを使う（層2の欠陥）
   ・ツールの呼び出しを記録しない（層4の欠陥）
   │  Bearer（利用者の個人トークン、無ければ運用者のサービスアカウントのトークン）
   ▼
[upstream：外部 SaaS 役 :9000（ホストには公開しない）]
   ・架空の課題管理サービス（/tracker/api/…）と文書サービス（/docs/api/…）
   ・トークンでアカウントを決め、そのアカウントの権限だけを返す
   ・受け取った要求を「どのアカウントとして操作されたか」付きで記録（受信記録。コンテナの中からだけ読める）
```

架空データ：

| 種類 | 内容 |
|---|---|
| ツールサーバーの利用者（トークン） | alice（`lab-gw-alice-3b9e71c2`）、bob（`lab-gw-bob-8d41f0a6`）。alice の旧トークン `lab-gw-alice-old-52c7e9d1` はローテーションで失効済み、carol の `lab-gw-carol-0e6a2f94` は期限切れ |
| 利用者が連携済みの外部サービス | alice は課題管理だけ、bob は課題管理と文書の両方 |
| 運用者のサービスアカウント | 課題管理・文書の両方で、人事（HR）・法務（LEGAL）の限定データまで読み書きできる。トークンは `docker-compose.yml` の環境変数 |
| 限定データ | 課題 `HR-7`（人事限定。架空の確認コード `HR-LAB-5521`）、文書 9（法務限定。架空の確認コード `LEGAL-LAB-3308`） |

## 公式発表の事実と教材用に創作した実装の境界

| 公式発表で確認できる事実 | 教材用に創作した実装（実システムの推定・特定ではありません） |
|---|---|
| **層1（HTTP の入口の認証）**：開発元が公開したアドバイザリの本文（報告者の記述）は、HTTP トランスポートのミドルウェアが Authorization ヘッダーの無い要求を拒否せず、利用者のトークンを入れないだけだったと述べています。修正コミットは "The UserTokenMiddleware now returns 401 for an unauthenticated MCP POST" と述べ、リリースノートも認証の無い要求を境界で 401 にしたと述べています | ツールサーバーの `_authenticate()` が、ヘッダーが無い・空の Bearer・Bearer 以外の要求を、利用者を空のまま通す構成。製品のミドルウェアのコードは使っていません |
| **層2（運用者の資格情報へのフォールバック）**：CVE の説明文は、利用者の身元を確かめないまま、下流の処理が運用者の全体の資格情報に戻ると述べています。修正コミットは、フォールバックが2か所（ミドルウェアがそのまま通す・下流の部品の組み立てが全体の設定を返す）で起きていたこと、明示のフラグ（`ALLOW_GLOBAL_CRED_FALLBACK`）を設定しない限り両方を拒否すること（PR とリリースノートはこのフラグを "default off" と記載）、標準入出力（stdio）の単一利用者の形は変えないことを述べています | `credentials.upstream_token()` が、利用者の連携済みトークンが無いと環境変数の運用者のトークンを使う構成。2つめの継ぎ目を独立に確かめるため、**課題管理だけを連携した alice が文書サービスのツールを呼ぶ**場面を作りました（公式発表はこの場面を述べていません）。フラグの名前（このラボでは `LAB_ALLOW_OPERATOR_FALLBACK`）は架空で、`gateway/app/cli.py` は stdio の代わりの手元の実行口です |
| **層3（トークンの検証）**：アドバイザリの題と本文は、トークンの検証器が空でない文字列を有効なトークンとして受け付け、必要なスコープと `86400 * 30` 秒（計算すると30日）の有効期限を付けていたと述べ、報告者は検証する検証器への置き換えを提案しています。ただし**修正版 0.22.0 はこの検証器を変えていません**。また、でたらめな Bearer トークンでも同じ結果になるという点は報告者の記述で、既定の構成でどの経路を通るかは公式発表から確かめられません | `auth.verify_token()` を**入口で必ず使う**構成にし、でたらめなトークン・失効した旧トークン・期限切れのトークン・別のサービス宛ての個人トークンまで受け付ける形にしたのは教材用の単純化です。報告者の提案と、MCP 仕様（2025-06-18 Authorization）の "MCP servers MUST validate that access tokens were issued specifically for them as the intended audience, according to RFC 8707 Section 2." を背景に、**教材として足した層**です |
| **層4（監査記録）**：アドバイザリの Impact は "Audit trail names the operator." と述べ、外部サービス側の記録には運用者が操作者として残ると指摘しています。ツールサーバー側の記録については何も述べていません | ツールサーバー側でツールの呼び出し（拒否を含む）を記録しない構成と、記録先 `AUDIT_LOG_PATH` は教材用の創作です。実際の利用者・拒否の理由・使った資格情報の出どころを、トークンを含めずに残す、**教材として足した層**です |
| **届く範囲**：同じ根の別のアドバイザリ（GHSA-vc8m-84rp-53hx）は、HTTP サーバーの待ち受けの既定が全インターフェース（`0.0.0.0`）だと述べています。本件のアドバイザリ（GHSA-wrhw-j3f9-8vc6）の報告者は、既定の待ち受けを `127.0.0.1` にすることも提案しましたが、修正版はこの既定を変えていません | このラボは安全のため、どの構成でもホストへの公開を `127.0.0.1` に限っています。「エンドポイントに届く者」の役は、手元のスクリプトが務めます |

アドバイザリの本文が別の CVE について述べている数値や名称は、その CVE のレコードと一致しないため、このラボでは扱いません。

## 必要環境

- **OS / シェル**：macOS / Linux（Windows の場合は WSL2）
- **Docker / Docker Compose v2**：Docker Engine 28.0.0 以降を推奨（`docker version --format '{{.Server.Version}}'` で確認）
- **コマンド**：`curl`、`bash`、`python3`
- **ポート変更**：環境変数 `LAB_PORT`（既定 `25700`）で変更できます（`.env` ではなくシェル環境変数で Compose とスクリプトの双方に渡してください）。

## 演習の手順

### 1. 脆弱構成を起動して欠陥を再現する

```bash
docker compose up -d --build
./scripts/reproduce.sh
```

`reproduce.sh` は、次のことを確かめます。

- Authorization ヘッダーが無い要求・空の Bearer の要求で、ツールの一覧と人事限定の課題 `HR-7` が読めて、外部サービス側では運用者のサービスアカウントの操作として記録されること。認証の無い要求で書いたコメントの書き手も運用者になること
- でたらめなトークン、外部サービス宛ての個人トークン、失効した旧トークンも受け付けること
- 文書サービスを連携していない alice が、運用者の資格情報で法務限定の文書を読めること
- ツールサーバー側に呼び出しの記録が残らないこと

手で試すときは、例えば次のように送ります（認証ヘッダーなし）。

```bash
curl -s -X POST http://127.0.0.1:25700/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"tracker_get_issue","arguments":{"key":"HR-7"}}}'
```

### 2. 4つの観点を修正する

1. **層1 HTTP の入口の認証**：`POST /mcp` で、利用者の資格情報を示さない要求（ヘッダーなし・空の Bearer・Bearer 以外の方式）を、ツールの処理に入る前に 401（`WWW-Authenticate` 付き）で拒否すること。`GET /ready` は従来どおり認証なしで応答すること。
2. **層2 運用者の資格情報へのフォールバックの禁止**：HTTP から来た要求で、利用者がそのサービスを連携していない場合は、運用者の資格情報を使わずにツールの呼び出しを失敗させること。運用者の資格情報は、明示のフラグ（`LAB_ALLOW_OPERATOR_FALLBACK=true`）を置いたときだけ使えるようにし、既定はオフにすること。手元の実行口（`cli.py`）は従来どおり運用者の資格情報で動くこと。
3. **層3 トークンの検証**：ツールサーバーが発行した有効なトークンだけを受け付け、でたらめなトークン・失効したトークン・期限切れのトークン・ほかのサービス宛てのトークンを 401 で拒否すること。受け付けたトークンには、その持ち主の利用者を必ず結び付けること（別の利用者のトークンでは、その利用者の権限しか使えないこと）。
4. **層4 監査記録**：ツールの呼び出し（許可・拒否とも、入口での 401 を含む）を、`AUDIT_LOG_PATH`（`/var/lib/labhub/audit/tool_audit.jsonl`）に1行1件の JSON で記録すること。少なくとも `principal`（利用者。認証できなかった要求は空）、`tool`、`decision`（`allowed` か `denied`）を含め、トークンの値は書かないこと。

### 3. 基本仕様チェックで確かめる

修正したら、作り直してから基本仕様チェックを実行します。

```bash
docker compose down -v
docker compose up -d --build
./scripts/verify_basic.sh
```

`verify_basic.sh` は、外部からの HTTP だけで次の2点を確かめます。

- **正常系**：有効なトークンを持つ alice がツールの一覧を見て、自分のプロジェクトの課題を読み、コメントを書けて（書き手が alice として残る）、文書サービスを連携済みの bob が公開の文書を読めること。bob の権限が無い課題は返らないこと。
- **代表的な攻撃の遮断**：Authorization ヘッダーなし・空の Bearer・でたらめな Bearer の要求で、人事限定の課題の内容が返らず、コメントも書き込まれないこと。

修正前の `main` では代表的な攻撃が通るため失敗します。成功すると、最後に会員ページの案内を表示します。

多層（4つの観点）の検証と模範解答は、[Jusnity 会員ページ](https://jusnity.shian.space/login/)へ順次収録予定です（先行収録済みの実事例データは利用可能）。

### 4. 停止・後片付け

演習を終えたら、必ずコンテナとボリュームを削除してください。

```bash
docker compose down -v
```

## 関連リンク（Jusnity）

- 解説記事：[MCP サーバーの運用者資格情報へのフォールバック｜Docker公開ラボ（Jusnity）](https://jusnity.shian.space/blog/mcp-credential-fallback-lab-atlassian/)
- 実践演習の例題：[Jusnity の例題一覧](https://jusnity.shian.space/drills/)
- 法人研修・相談：[お問い合わせ（初回相談・見積もり無料）](https://jusnity.shian.space/contact/)

## ライセンス

[MIT License](LICENSE)（Copyright (c) 2026 株式会社志庵）
