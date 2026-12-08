# doctor-spot-jobs セットアップ手順

create-project で生成。モジュール: gws, python, context7

## 1. 配置（ホスト）

1. `.agents/_staged/doctor-spot-jobs/` を `%USERPROFILE%\workspace\doctor-spot-jobs\` へコピーする（ディレクトリ名がコンテナ名になる）。
   workspace 直下（`.container/` と同じ階層）に置くこと。compose が `../../.container/base.yml` を extends するため、ほかの場所では起動できない。
2. `%USERPROFILE%\workspace\doctor-spot-jobs` で `git init`。

## 2. 環境変数（ホスト）

コンテナには次のホスト環境変数が渡される（ホストに無いものは渡らない）。値を変えたら `llm -Rebuild`。
`ANTHROPIC_API_KEY`・`ANTIGRAVITY_API_KEY` は `.container/base.yml` が全コンテナに渡す。

- `GITHUB_TOKEN`
- `GH_TOKEN`
- `GITHUB_MCP_PAT`
- `TODOIST_API_KEY`
- `GWS_MCP_CLIENT_ID`
- `GWS_MCP_CLIENT_SECRET`
- `CONTEXT7_API_KEY`

## 3. 起動

`llm doctor-spot-jobs`

## 4. モジュールごとの設定

### gws (Google Workspace CLI)

- ホストで事前に `gws auth login` 済みであること（`%USERPROFILE%\.config\gws\client_secret.json` が存在すること）。
- コンテナ起動後、ホストで `gws-login doctor-spot-jobs` を実行。確認: コンテナ内で `gws auth status`。

### Python (uv 管理)

- 依存はプロジェクト内で `uv init` / `uv add` で管理する。

## 5. 確認

- コンテナ内で `claude mcp list` を実行し、次の MCP が有効になっていること:
  `filesystem`, `memory`, `sequential-thinking`, `fetch`, `git`, `github`, `todoist`, `google_workspace`
