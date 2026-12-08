# doctor-spot-jobs

医師（ユーザー本人）向けに、スポットバイト案件を自動で巡回して条件で選別し、Google スプレッドシートに記録する CLI。使うのは本人だけ。用語と決定の理由は `CONTEXT.md` を参照。

## 成果物
Python の CLI `spotjobs`。`uv run python -m spotjobs run` を 1 回実行すると、次の順に処理する。
1. **login**：対象サイトにログインする。
2. **fetch**：案件の一覧と詳細ページを取得する。
3. **extract**：Claude API で、ページ本文を決まった形の JSON に変換する。
4. **score**：必須条件と加点条件で判定する。
5. **sink**：結果を Google スプレッドシートに書き込む。

`--dry-run` を付けると、シートには書かず標準出力に表示する。

## 技術スタック（create-project で選んだもの）
- **python**：uv で管理する。依存は `uv add` で追加する（playwright、anthropic、python-dotenv、Sheets のクライアント）。
- **gws**：Google Workspace の CLI と MCP。スプレッドシートの読み書きに使う。認証は `SETUP.md` の `gws-login` の手順に従う。
- **context7**：選んではいるが、template の `.mcp.json` に定義が無いため有効になっていない。ドキュメントは fetch で読む。
- **ブラウザ**：base イメージに入っている `/usr/bin/chromium` を Playwright から `executable_path` で指定し、ヘッドレスで使う。`playwright install` は不要。
- **LLM**：Anthropic SDK を使う。`ANTHROPIC_API_KEY` は base.yml が渡す。モデルは `config/app.json` の `llm_model` で指定する（既定は `claude-sonnet-5-5`）。

## 外部サービス
- **求人サイト**：MRT、エムスリーキャリアエージェンシー。ほかのサイトも後で追加する。いずれもログインしないと案件が見えない。二段階認証は無い。
- **Google スプレッドシート**：全件を記録する。通過した案件も除外した案件も、スコアと理由を付けて残す。
- **Claude API**：抽出に使う。送るのは案件ページの本文だけで、ログイン情報は送らない。

## 設定（すべて JSON の変数。コードに条件を直書きしない）
- `config/sites.json`：対象サイトの一覧。1 件ごとに次の項目を持つ。
  - `id`、`name`、`enabled`
  - `login`：`url`、`id_selector`、`password_selector`、`submit_selector`、`logged_in_selector`、`credential_env`（例：`{"id": "MRT_LOGIN_ID", "password": "MRT_PASSWORD"}`）
  - `search_urls[]`、`list_item_selector`、`detail_link_selector`、`max_pages`、`min_interval_sec`

  サイトを追加するときは、ここに 1 件追記し、`secrets/credentials.env` に 2 行足すだけで済むようにする。
- `config/criteria.json`：判定の条件。各条件に `mode`（`"required"` か `"bonus"`）と `weight` を持たせる。
  - `availability`：`weekdays`、`time_ranges`、`available_dates`、`ng_dates`。勤務できる日はここだけで管理し、カレンダーとは連携しない。
  - `work_types`：日勤、当直、宅直
  - `pay`：`min_hourly`、`min_daily`、`transport_required`
  - `location`：`areas[]`、`max_travel_min`
  - `specialties`：可とする科と NG の科
  - `duties`：可とする業務と NG の業務、`max_patients`、`ambulance_max`、`sleep_expected`
  - `ng_keywords[]`、`ng_facilities[]`、`score_threshold`
- `config/app.json`：`spreadsheet_id`、`sheet_name`、`chromium_path`、`headless`、`llm_model`
- `secrets/credentials.env`：ログイン ID とパスワード。gitignore の対象にする。python-dotenv で読む。
- `state/`：サイトごとの storage_state、ログインに失敗したときのスクリーンショット、取得済み URL。gitignore の対象にする。

## 実装の方針
- **login**：まず `state/<site>.json` の storage_state を使う。`logged_in_selector` が見つからないときだけ、ID とパスワードを自動入力する。失敗したら、スクリーンショットを `state/` に残してそのサイトを飛ばす。
- **fetch**：ページを開く間隔は `min_interval_sec` 以上あける。取得済みの URL は飛ばす。
- **extract**：出力の形（日時、勤務形態、報酬、場所、診療科、業務、患者数、救急車、寝当直度、本文の根拠）をスキーマで固定する。読み取れない項目は null にする。
- **score**：外部に依存しない純関数にする。返り値は（通過したか、スコア、理由のリスト）。単体テストを必ず書く。
- **ホスト側**：`scripts/run-screening.ps1` から `docker exec doctor-spot-jobs uv run python -m spotjobs run` を実行し、Windows タスクスケジューラで 1 日 2 回動かす。

## 成功基準
- 条件に合う案件が、スコアと理由付きでシートに並ぶ。
- `criteria.json` を書き換えると、コードを直さなくても判定が変わる。これを単体テストで確かめる。
- サイトの追加が `sites.json` と `credentials.env` の追記だけで済む。

## やらないこと
- ログイン以外の操作はサイト上で行わない（応募、問い合わせ、お気に入りなど）。応募は本人が手で行う。
- ID とパスワードを、コード、JSON 設定、シート、ログ、git、LLM への入力に出さない。
- 医籍番号などの個人の資格情報は扱わない。
- 高い頻度でアクセスしない。各サイトの利用規約は本人が確認する。
