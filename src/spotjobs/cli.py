"""CLI: `python -m spotjobs run [--dry-run] [--site ID]` / `python -m spotjobs login SITE_ID`。

1 件の抽出失敗やサイト単位の失敗では止めず、最後に件数のサマリを標準エラーに出す
（--dry-run の標準出力は JSON だけにするため）。
"""

import argparse
import logging
import os
import sys
from pathlib import Path

from spotjobs import browser, extract, score, sink
from spotjobs.config import load_config, missing_fetch_settings, missing_login_settings, select_sites

log = logging.getLogger("spotjobs")

DEFAULT_ENV_FILE = "secrets/credentials.env"


def _load_env(path: str) -> None:
    """credentials.env を読む。無くてもよい（環境変数に既にあればそれを使う）。"""
    if not path or not Path(path).is_file():
        return
    from dotenv import load_dotenv

    load_dotenv(path, override=False)


class MissingApiKey(Exception):
    pass


def _make_client():
    import anthropic

    # キーが無いと SDK は案件ごとに TypeError を出すだけなので、最初にはっきり止める
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise MissingApiKey
    return anthropic.Anthropic()


def _runnable(site: dict, need_fetch: bool) -> bool:
    missing = missing_login_settings(site) + (missing_fetch_settings(site) if need_fetch else [])
    if missing:
        log.warning("site %s: not configured, skipped (missing: %s)", site.get("id"), ", ".join(missing))
        return False
    return True


def _process(url, html, site_id, client, model, criteria) -> dict:
    extracted = extract.extract(html, client, model)
    passed, total, reasons = score.score(extracted, criteria)
    return {"url": url, "site": site_id, "fetched_at": sink.now_iso(), "passed": passed,
            "score": total, "reasons": reasons, "extracted": extracted}


def cmd_run(args, cfg) -> int:
    app, criteria = cfg["app"], cfg["criteria"]
    sites = select_sites(cfg["sites"], args.site)
    if args.site and not sites:
        log.error("unknown site: %s", args.site)
        return 2
    summary = {"sites_ok": 0, "sites_skipped": 0, "sites_failed": 0,
               "fetched": 0, "extract_failed": 0, "passed": 0, "records": 0}
    targets = [s for s in sites if _runnable(s, need_fetch=True)]
    summary["sites_skipped"] = len(sites) - len(targets)
    records: list[dict] = []

    if targets:
        seen = sink.fetched_urls(app["output_dir"])
        client = None
        with browser.launch(app) as b:
            for site in targets:
                sid = site["id"]
                ctx = None
                try:
                    th = browser.Throttle(site.get("min_interval_sec") or 0)
                    ctx = browser.login(b, site, args.state_dir, th)
                    if ctx is None:
                        summary["sites_failed"] += 1
                        continue
                    for n, (url, html) in enumerate(browser.fetch(ctx, site, th, seen)):
                        if args.limit is not None and n >= args.limit:
                            break
                        summary["fetched"] += 1
                        try:
                            client = client or _make_client()
                            records.append(_process(url, html, sid, client, app["llm_model"], criteria))
                        except MissingApiKey:
                            log.error("ANTHROPIC_API_KEY is not set; stopping")
                            return 1
                        except Exception as e:
                            summary["extract_failed"] += 1
                            log.warning("extract failed %s (%s)", url, type(e).__name__)
                    summary["sites_ok"] += 1
                except Exception as e:
                    summary["sites_failed"] += 1
                    log.warning("site %s: failed (%s)", sid, type(e).__name__)
                finally:
                    if ctx is not None:
                        ctx.close()

    if records:
        if args.dry_run:
            sink.StdoutSink().write(records)
        else:
            sink.JsonSink(app["output_dir"]).write(records)
            sink.CsvSink(app["output_dir"], app["csv_columns"]).write(records)
    summary["records"] = len(records)
    summary["passed"] = sum(1 for r in records if r["passed"])
    print("summary: " + " ".join(f"{k}={v}" for k, v in summary.items()), file=sys.stderr)
    return 0


def cmd_login(args, cfg) -> int:
    sites = [s for s in cfg["sites"] if s.get("id") == args.site_id]
    if not sites:
        print(f"unknown site: {args.site_id}", file=sys.stderr)
        return 2
    site = sites[0]
    ok = False
    if _runnable(site, need_fetch=False):
        with browser.launch(cfg["app"]) as b:
            ctx = browser.login(b, site, args.state_dir, browser.Throttle(site.get("min_interval_sec") or 0))
            if ctx is not None:
                ctx.close()
                ok = True
    print(f"login {'ok' if ok else 'failed'}: {site['id']}")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="spotjobs")
    p.add_argument("--config-dir", default="config", help="設定ファイルのディレクトリ（既定 config）")
    p.add_argument("--state-dir", default="state", help="storage_state とスクリーンショットの置き場（既定 state）")
    p.add_argument("--env-file", default=DEFAULT_ENV_FILE, help="ログイン情報の .env（無くてもよい）")
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="巡回して判定し、結果を書き出す")
    r.add_argument("--dry-run", action="store_true", help="ファイルに書かず標準出力に表示する")
    r.add_argument("--site", help="このサイト ID だけを対象にする")
    r.add_argument("--limit", type=int, help="サイトごとに取得する詳細ページの上限（試運転用）")
    lg = sub.add_parser("login", help="ログインして storage_state を保存するだけ")
    lg.add_argument("site_id")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)
    _load_env(args.env_file)
    cfg = load_config(args.config_dir)
    if args.command == "run":
        return cmd_run(args, cfg)
    return cmd_login(args, cfg)
