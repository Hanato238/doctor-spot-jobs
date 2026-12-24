# doctor-spot-jobs

医師（ユーザー本人）向けに、スポットバイト案件を自動で巡回して条件で選別し、結果を JSON（正本）と CSV（閲覧用）に出力する CLI（スプレッドシートや HTML への反映は、後で JSON を読む sink や画面を足して対応する）。使うのは本人だけ。用語と決定の理由は `CONTEXT.md` を参照。

## 成果物
Python の CLI `spotjobs`。`uv run python -m spotjobs run` を 1 回実行すると、次の順に処理する。
1. **login**：対象サイトにログインする。
2. **fetch**：案件の一覧と詳細ページを取得する。
3. **extract**：Claude API で、ページ本文を決まった形の JSON に変換する。
4. **score**：必須条件で受けられない案件を足切りし、優先業務などを加点する。
5. **sink**：結果をコンテナ内の `output/` に JSON と CSV で書き出す。
6. **plan**：`jobs.json` 全件から勤務日程を最適化し、`output/plan.json`・`output/plan.csv` に書く。`python -m spotjobs plan` で巡回せずに作り直せる。
7. **report**：`jobs.json` と plan から、ソート・絞り込みできる単一ファイルの `output/report.html` を作る（plan と同時。外部リソース無し）。

`--dry-run` を付けると、ファイルには書かず標準出力に `{"records": [...], "plan": {...}}` を表示する。

## 技術スタック（create-project で選んだもの）
- **python**：uv で管理する。依存は `uv add` で追加する（playwright、anthropic、python-dotenv）。JSON と CSV は標準ライブラリの `json`・`csv` で書く。
- **gws**：構成には入っているが今は使わない（ホストの OAuth クライアントが未設定のため）。
- **context7**：選んではいるが、template の `.mcp.json` に定義が無いため有効になっていない。ドキュメントは fetch で読む。
- **ブラウザ**：base イメージに入っている `/usr/bin/chromium` を Playwright から `executable_path` で指定し、ヘッドレスで使う。`playwright install` は不要。
- **LLM**：Anthropic SDK を使う。`ANTHROPIC_API_KEY` は base.yml が渡す。モデルは `config/app.json` の `llm_model` で指定する（既定は `claude-haiku-5-5`。抽出は定型なので安いモデルで足りる。精度が足りなければ `claude-sonnet-5-5` に上げる）。`llm_backend` が `agy`（既定は `anthropic`）なら、Anthropic SDK の代わりに agy CLI（`extract.AgyClient`）で抽出する。`agy_model`（空なら agy の既定）・`agy_effort`・`agy_timeout_sec` で調整し、事前に `agy` を一度対話で起動してログインしておく。

## 外部サービス
- **求人サイト**：MRT、エムスリーキャリアエージェンシー。ほかのサイトも後で追加する。いずれもログインしないと案件が見えない。MRT だけメールの確認コード（6 桁、10 分有効）による二段階認証がある。初回と「デバイスを記憶」の期限切れのときは、本人が `scripts/inspect_page.py --login mrt` のあと 10 分以内に `--2fa mrt <コード>` を実行して `state/mrt.json` を作り直す（定期実行ではコードを入れず、コード画面で止まったら MRT を飛ばす）。
- **出力**：外部サービスには書かない。JSON と CSV をコンテナ内（プロジェクトの `output/`、ホストからも見える）に置く。
- **Claude API**：抽出に使う。送るのは案件ページの本文だけで、ログイン情報は送らない。

## 設定（すべて JSON の変数。コードに条件を直書きしない）
- `config/sites.json`：対象サイトの一覧。1 件ごとに次の項目を持つ。
  - `id`、`name`、`enabled`
  - `login`：`url`、`id_selector`、`password_selector`、`submit_selector`、`logged_in_selector`、`credential_env`（例：`{"id": "MRT_LOGIN_ID", "password": "MRT_PASSWORD"}`）、`two_factor`（任意。`url`、`code_selector`、`remember_selector`、`submit_selector`。`inspect_page.py --2fa` だけが使う）
  - `search_urls[]`、`list_item_selector`、`detail_link_selector`、`next_page_selector`（任意。次ページへのリンク。空なら 1 ページだけ）、`max_pages`、`min_interval_sec`
  - `search_label`（任意。巡回条件の人が読む説明。report.html の ⚙（巡回・足切りの条件、読み取り専用）に出す。URL は畳んで併記）
  - `drop_query_params[]`（任意。詳細 URL から除くクエリパラメータ名。同じ案件の二重記録を防ぐ。取得済み URL の比較にも同じ除去をかける）

  サイトを追加するときは、ここに 1 件追記し、`secrets/credentials.env` に 2 行足すだけで済むようにする。
- `config/criteria.json`：足切りの条件と plan の設定。各条件に `mode`（`"required"` か `"bonus"`）と `weight` を持たせる。値が null・空の条件は判定しない（不明も出さない）。公開リポジトリにそのままコミットしてよい（本人確認済み）。
  - `availability`：`weekdays`（mon〜sun）、`holidays`（true なら祝日は曜日に関係なく可。jpholiday が無ければ祝日判定はしない）、`time_ranges`（空なら制限なし）、`available_dates`、`ng_dates`（本業の当直明けなどを本人が書く）。カレンダーとは連携しない。
  - `work_types`：`allowed`（day=日勤、night_duty=当直、home_call=宅直）
  - `pay`：`min_hourly`、`min_daily`、`ng_hourly_at_or_below`（実質時給がこの額「以下」なら足切り。8000 なら 8000 円ちょうども不可。実質時給は `hourly_pay`、無ければ `daily_pay` ÷ 勤務時間。日またぎは翌日まで、休憩は引かない。求められなければ不明で足切りしない）、`transport_required`
  - `location`：`areas[]`（`area` に部分一致）、`max_travel_min`
  - `specialties`：`allowed`・`ng`、`ng_requires_specialist`（専門医資格が必要な案件を落とす）
  - `duties`：`preferred`（当たれば `weight` を加点）、`allowed`・`ng`、`max_patients`、`ambulance_max`、`sleep_expected`
  - `ng_keywords.values[]`、`ng_facilities.values[]`、`score_threshold`
  - `planning`：`facility_penalty_yen`、`known_facilities[]`（既に勤務している施設。数に入れない）、`min_gap_same_city_min`、`min_gap_other_min`、`preferred_bonus_yen`（優先業務の案件を、給与にこの額を足したものとして比べる。出力の pay は実際の給与のまま。0 で無効）
- `config/app.json`：`output_dir`（既定 `output`）、`csv_columns[]`（列の順番）、`chromium_path`、`headless`、`llm_model`、`llm_backend`（`anthropic` / `agy`）、`agy_model`・`agy_effort`・`agy_timeout_sec`（agy 使用時）、`report_prefectures[]`（report.html に出す都道府県。空なら全件。読み取れない案件は隠す）、`report_pay_filters`（report.html の金額欄の初期値。勤務形態ごとに `min_hourly`・`min_total`）
- `secrets/credentials.env`：ログイン ID とパスワード。gitignore の対象にする。python-dotenv で読む。
- `output/`：出力の JSON と CSV。個人の勤務条件が分かるので gitignore の対象にする。
- `state/`：サイトごとの storage_state、ログインに失敗したときのスクリーンショット、取得済み URL。gitignore の対象にする。

## 実装の方針
- **login**：まず `state/<site>.json` の storage_state を使う。`logged_in_selector` が見つからないときだけ、ID とパスワードを自動入力する。失敗したら、スクリーンショットを `state/` に残してそのサイトを飛ばす。
- **fetch**：ページを開く間隔は `min_interval_sec` 以上あける。取得済みの URL は飛ばす。
- **extract**：出力の形（日時、勤務形態、報酬、場所、診療科、業務、患者数、救急車、寝当直度、本文の根拠）をスキーマで固定する。読み取れない項目は null にする。
- **score**：外部に依存しない純関数にする。返り値は（通過したか、スコア、理由のリスト）。役割は足切りで、passed は足切りを通ったか。判定に使わない項目の不明は理由に出さない。単体テストを必ず書く。
- **plan**（`plan.py`、純関数）：passed の案件のうち今日以降で日付・時刻・給与（`daily_pay`、無ければ時給 × 時間）が揃うものから、勤務の組み合わせを選ぶ。
  - 目的関数：（給与合計 + `preferred_bonus_yen` × 優先業務の勤務数）− `facility_penalty_yen` ×（選んだ施設のうち `known_facilities` に無いものの数。期間全体で数える）。新しい施設は給与が 2 万円以上増えるときだけ増やす。
  - 制約：全期間で時間帯が重ならない（end <= start は翌日までの当直）。別施設の間は同じ区市（`city`）で 30 分、それ以外で 60 分あける。同じ施設は間隔不要。
  - 解法：使う施設集合を決めて重み付き区間スケジューリング（DP）で解き、施設の追加・削除・入れ替えの局所探索で改善が止まるまで回す（厳密解ではない）。
  - 出力：`plan.json`（型を保つ）と `plan.csv`（BOM 付き UTF-8、1 行 1 勤務、日付順。列は date, start, end, facility, city, pay, url, preferred, new_facility）。`plan.json` の各勤務にも `preferred`（優先業務か）を出す。
- **sink**：書き出す先を差し替えられるように、`Sink` の小さなインターフェースにする。今は `JsonSink` と `CsvSink` を実装する。後で GAS の Web アプリに同じ JSON を POST する `GasSink` などを足せるようにする。
  - **`output/report.html`**（`sink.write_html`）：閲覧用。`jobs.json` 全件と plan を `<script type="application/json">` に埋め込み、インライン JS で描画する。`<` を `\u003c` に直して script 注入を防ぎ、表示は textContent のみ。案件一覧は区市（折りたたみのチェックボックス）と勤務形態ごとの金額（実質時給 ≥ または総額 ≥）で絞り込め、最後の状態と名前付きの保存を localStorage（端末ごと）に持つ。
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
- **ホスト側**：`scripts/run-screening.ps1` から `docker exec doctor-spot-jobs uv run python -m spotjobs run` を実行し、Windows タスクスケジューラで 1 日 2 回動かす。止まっていればコンテナを起こし、ログは `state/logs/run-*.log`（30 日で消す）に残し、終了コードを返す。登録例はスクリプト冒頭のコメントにある。
  - スマホからは、ホストで `tailscale serve --bg <ホスト上の output のパス>` を 1 回実行し、`https://<PC名>.<tailnet名>.ts.net/report.html` で見る（自分の tailnet の端末だけ。`tailscale funnel` は公開になるので使わない）。

## 成功基準
- 全案件が、スコアと理由付きで `output/jobs.json` に記録される。条件に合う案件は `output/passed.csv` にも並ぶ。
- `criteria.json` を書き換えると、コードを直さなくても判定が変わる。これを単体テストで確かめる。
- サイトの追加が `sites.json` と `credentials.env` の追記だけで済む。

## やらないこと
- ログイン以外の操作はサイト上で行わない（応募、問い合わせ、お気に入りなど）。応募は本人が手で行う。
- ID とパスワードを、コード、JSON 設定、出力（JSON・CSV）、ログ、git、LLM への入力に出さない。
- 医籍番号などの個人の資格情報は扱わない。
- 高い頻度でアクセスしない。各サイトの利用規約は本人が確認する。
