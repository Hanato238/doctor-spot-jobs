"""CLI: `python -m spotjobs run [--dry-run] [--site ID]` / `python -m spotjobs plan [--dry-run]` /
`python -m spotjobs login SITE_ID`。

1 件の抽出失敗やサイト単位の失敗では止めず、最後に件数のサマリを標準エラーに出す
（--dry-run の標準出力は JSON だけにするため）。run の最後に jobs.json 全件から勤務日程（plan）も作り直す。
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from spotjobs import browser, extract, plan, score, sink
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


def _make_client(app, sites):
    backend = app.get("llm_backend", "anthropic")
    if backend == "agy":
        # ログイン情報の環境変数は agy プロセスに渡さない
        drop = ["ANTHROPIC_API_KEY"]
        for s in sites:
            drop += [v for v in ((s.get("login") or {}).get("credential_env") or {}).values() if v]
        return extract.AgyClient(model=app.get("agy_model"), effort=app.get("agy_effort", "low"),
                                 timeout_sec=app.get("agy_timeout_sec", 180), drop_env=drop)
    if backend != "anthropic":
        raise ValueError(f"unknown llm_backend: {backend}")
    # キーが無いと SDK は案件ごとに TypeError を出すだけなので、最初にはっきり止める
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise MissingApiKey
    import anthropic

    return anthropic.Anthropic()


def _runnable(site: dict, need_fetch: bool) -> bool:
    missing = missing_login_settings(site) + (missing_fetch_settings(site) if need_fetch else [])
    if missing:
        log.warning("site %s: not configured, skipped (missing: %s)", site.get("id"), ", ".join(missing))
        return False
    return True


def _process(url, html, site_id, client, model, criteria, usage=None) -> dict:
    extracted = extract.extract(html, client, model, usage=usage)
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
    usage = {"input_tokens": 0, "output_tokens": 0}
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
                    for n, (url, html) in enumerate(browser.fetch(ctx, site, th, seen, limit=args.limit)):
                        if args.limit is not None and n >= args.limit:
                            break
                        summary["fetched"] += 1
                        try:
                            client = client or _make_client(app, cfg["sites"])
                            records.append(_process(url, html, sid, client, app["llm_model"], criteria, usage))
                        except MissingApiKey:
                            log.error("ANTHROPIC_API_KEY is not set; stopping")
                            return 1
                        except extract.AgyAuthError:
                            log.error("agy is not authenticated; run `agy` once interactively to log in; stopping")
                            return 1
                        except Exception as e:
                            summary["extract_failed"] += 1
                            # API エラーの本文はスキーマ不備などの理由を含む。ログイン情報は API に送らないので出してよい
                            log.warning("extract failed %s (%s: %s)", url, type(e).__name__,
                                        str(getattr(e, "message", "") or e)[:500])
                    summary["sites_ok"] += 1
                except Exception as e:
                    summary["sites_failed"] += 1
                    log.warning("site %s: failed (%s)", sid, type(e).__name__)
                finally:
                    if ctx is not None:
                        ctx.close()

    if args.dry_run:
        # 書かずに、既存の jobs.json に今回の結果を重ねたもので plan を作る
        merged = {j["url"]: j for j in sink.load_jobs(app["output_dir"])}
        merged.update((r["url"], r) for r in records)
        p = _make_plan(list(merged.values()), criteria)
        print(json.dumps({"records": records, "plan": p}, ensure_ascii=False, indent=2))
    else:
        if records:
            sink.JsonSink(app["output_dir"]).write(records)
            sink.CsvSink(app["output_dir"], app["csv_columns"]).write(records)
        p = _make_plan(sink.load_jobs(app["output_dir"]), criteria)
        sink.write_plan(app["output_dir"], p)
        sink.write_html(app["output_dir"], sink.load_jobs(app["output_dir"]), p, _report_cfg(cfg))
    summary["records"] = len(records)
    summary["passed"] = sum(1 for r in records if r["passed"])
    summary.update(usage)
    summary.update(_plan_summary(p))
    print("summary: " + " ".join(f"{k}={v}" for k, v in summary.items()), file=sys.stderr)
    return 0


def _report_cfg(cfg: dict) -> dict:
    app = cfg["app"]
    # login 節と credential_env は含めない（巡回条件の表示用に必要な項目だけ渡す）
    crawl = [{"name": s.get("name") or s.get("id"), "search_label": s.get("search_label"),
              "search_urls": s.get("search_urls") or [], "max_pages": s.get("max_pages"),
              "min_interval_sec": s.get("min_interval_sec")}
             for s in cfg.get("sites", []) if s.get("enabled")]
    return {"prefectures": app.get("report_prefectures", []), "pay_filters": app.get("report_pay_filters", {}),
            "crawl": crawl, "criteria": cfg.get("criteria") or {}}


def _make_plan(jobs: list[dict], criteria: dict) -> dict:
    today = datetime.now(sink.JST).date()
    return plan.plan(jobs, criteria, today)


def _plan_summary(p: dict) -> dict:
    return {"plan_shifts": sum(len(d["shifts"]) for d in p["days"]), "plan_pay": p["total_pay"],
            "plan_new_facilities": p["new_facility_count"]}


def cmd_plan(args, cfg) -> int:
    """巡回せずに、jobs.json から勤務日程だけを作り直す。"""
    app = cfg["app"]
    p = _make_plan(sink.load_jobs(app["output_dir"]), cfg["criteria"])
    if args.dry_run:
        print(json.dumps(p, ensure_ascii=False, indent=2))
    else:
        sink.write_plan(app["output_dir"], p)
        sink.write_html(app["output_dir"], sink.load_jobs(app["output_dir"]), p, _report_cfg(cfg))
    print("summary: " + " ".join(f"{k}={v}" for k, v in _plan_summary(p).items()), file=sys.stderr)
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
    pl = sub.add_parser("plan", help="巡回せずに jobs.json から勤務日程（plan.json・plan.csv）を作り直す")
    pl.add_argument("--dry-run", action="store_true", help="ファイルに書かず標準出力に表示する")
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
    if args.command == "plan":
        return cmd_plan(args, cfg)
    return cmd_login(args, cfg)
