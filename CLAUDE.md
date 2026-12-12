# doctor-spot-jobs

医師（ユーザー本人）向けに、スポットバイト案件を自動で巡回して条件で選別し、結果を JSON（正本）と CSV（閲覧用）に出力する CLI（スプレッドシートや HTML への反映は、後で JSON を読む sink や画面を足して対応する）。使うのは本人だけ。用語と決定の理由は `CONTEXT.md` を参照。

## 成果物
Python の CLI `spotjobs`。`uv run python -m spotjobs run` を 1 回実行すると、次の順に処理する。
1. **login**：対象サイトにログインする。
2. **fetch**：案件の一覧と詳細ページを取得する。
3. **extract**：Claude API で、ページ本文を決まった形の JSON に変換する。
4. **score**：必須条件と加点条件で判定する。
5. **sink**：結果をコンテナ内の `output/` に JSON と CSV で書き出す。

`--dry-run` を付けると、ファイルには書かず標準出力に表示する。

## 技術スタック（create-project で選んだもの）
- **python**：uv で管理する。依存は `uv add` で追加する（playwright、anthropic、python-dotenv）。JSON と CSV は標準ライブラリの `json`・`csv` で書く。
- **gws**：構成には入っているが今は使わない（ホストの OAuth クライアントが未設定のため）。
- **context7**：選んではいるが、template の `.mcp.json` に定義が無いため有効になっていない。ドキュメントは fetch で読む。
- **ブラウザ**：base イメージに入っている `/usr/bin/chromium` を Playwright から `executable_path` で指定し、ヘッドレスで使う。`playwright install` は不要。
- **LLM**：Anthropic SDK を使う。`ANTHROPIC_API_KEY` は base.yml が渡す。モデルは `config/app.json` の `llm_model` で指定する（既定は `claude-haiku-5-5`。抽出は定型なので安いモデルで足りる。精度が足りなければ `claude-sonnet-5-5` に上げる）。

## 外部サービス
- **求人サイト**：MRT、エムスリーキャリアエージェンシー。ほかのサイトも後で追加する。いずれもログインしないと案件が見えない。二段階認証は無い。
- **出力**：外部サービスには書かない。JSON と CSV をコンテナ内（プロジェクトの `output/`、ホストからも見える）に置く。
- **Claude API**：抽出に使う。送るのは案件ページの本文だけで、ログイン情報は送らない。

## 設定（すべて JSON の変数。コードに条件を直書きしない）
- `config/sites.json`：対象サイトの一覧。1 件ごとに次の項目を持つ。
  - `id`、`name`、`enabled`
  - `login`：`url`、`id_selector`、`password_selector`、`submit_selector`、`logged_in_selector`、`credential_env`（例：`{"id": "MRT_LOGIN_ID", "password": "MRT_PASSWORD"}`）
  - `search_urls[]`、`list_item_selector`、`detail_link_selector`、`next_page_selector`（任意。次ページへのリンク。空なら 1 ページだけ）、`max_pages`、`min_interval_sec`

  サイトを追加するときは、ここに 1 件追記し、`secrets/credentials.env` に 2 行足すだけで済むようにする。
- `config/criteria.json`：判定の条件。各条件に `mode`（`"required"` か `"bonus"`）と `weight` を持たせる。
  - `availability`：`weekdays`、`time_ranges`、`available_dates`、`ng_dates`。勤務できる日はここだけで管理し、カレンダーとは連携しない。
  - `work_types`：日勤、当直、宅直
  - `pay`：`min_hourly`、`min_daily`、`transport_required`
  - `location`：`areas[]`、`max_travel_min`
  - `specialties`：可とする科と NG の科
  - `duties`：可とする業務と NG の業務、`max_patients`、`ambulance_max`、`sleep_expected`
  - `ng_keywords[]`、`ng_facilities[]`、`score_threshold`
- `config/app.json`：`output_dir`（既定 `output`）、`csv_columns[]`（列の順番）、`chromium_path`、`headless`、`llm_model`
- `secrets/credentials.env`：ログイン ID とパスワード。gitignore の対象にする。python-dotenv で読む。
- `output/`：出力の JSON と CSV。個人の勤務条件が分かるので gitignore の対象にする。
- `state/`：サイトごとの storage_state、ログインに失敗したときのスクリーンショット、取得済み URL。gitignore の対象にする。

## 実装の方針
- **login**：まず `state/<site>.json` の storage_state を使う。`logged_in_selector` が見つからないときだけ、ID とパスワードを自動入力する。失敗したら、スクリーンショットを `state/` に残してそのサイトを飛ばす。
- **fetch**：ページを開く間隔は `min_interval_sec` 以上あける。取得済みの URL は飛ばす。
- **extract**：出力の形（日時、勤務形態、報酬、場所、診療科、業務、患者数、救急車、寝当直度、本文の根拠）をスキーマで固定する。読み取れない項目は null にする。
- **score**：外部に依存しない純関数にする。返り値は（通過したか、スコア、理由のリスト）。単体テストを必ず書く。
- **sink**：書き出す先を差し替えられるように、`Sink` の小さなインターフェースにする。今は `JsonSink` と `CsvSink` を実装する。後で GAS の Web アプリに同じ JSON を POST する `GasSink` などを足せるようにする。
  - **正本は `output/jobs.json`**：全件の累積。案件 URL を主キーにし、既にある案件は更新、無ければ追加する。次の実行では、ここから前回までの結果を読む。形は次のとおり。
    ```json
    { "schema_version": 1, "generated_at": "2026-12-10T08:00:00+09:00",
      "jobs": [ { "url": "...", "site": "mrt", "fetched_at": "...", "passed": true, "score": 12,
                  "reasons": [ { "kind": "required_ng", "criterion": "pay", "detail": "時給 8000 円 < 10000 円" } ],
                  "extracted": { "...抽出スキーマの各項目。読めないものは null..." } } ] }
    ```
    型はそのまま保つ（数値は数値、真偽値は真偽値、空欄は null、理由は配列、日時は ISO 8601 で +09:00 付き）。UTF-8（BOM なし）、`ensure_ascii=False`、インデント 2。形を変えたら `schema_version` を上げる。
  - **CSV は閲覧用で、`jobs.json` から作る**：`output/jobs.csv`（全件）と `output/passed.csv`（通過した案件だけ。スコアの高い順）を毎回作り直す。列は `config/app.json` の `csv_columns` の順。`reasons` は `; ` で連結する。文字コードは BOM 付き UTF-8（Excel でそのまま開けるように）。
  - どのファイルも一時ファイルに書いてから置き換え、途中で止まっても壊れないようにする。
- **ホスト側**：`scripts/run-screening.ps1` から `docker exec doctor-spot-jobs uv run python -m spotjobs run` を実行し、Windows タスクスケジューラで 1 日 2 回動かす。

## 成功基準
- 全案件が、スコアと理由付きで `output/jobs.json` に記録される。条件に合う案件は `output/passed.csv` にも並ぶ。
- `criteria.json` を書き換えると、コードを直さなくても判定が変わる。これを単体テストで確かめる。
- サイトの追加が `sites.json` と `credentials.env` の追記だけで済む。

## やらないこと
- ログイン以外の操作はサイト上で行わない（応募、問い合わせ、お気に入りなど）。応募は本人が手で行う。
- ID とパスワードを、コード、JSON 設定、出力（JSON・CSV）、ログ、git、LLM への入力に出さない。
- 医籍番号などの個人の資格情報は扱わない。
- 高い頻度でアクセスしない。各サイトの利用規約は本人が確認する。
