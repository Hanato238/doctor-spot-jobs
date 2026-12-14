"""サイトのページを開き、要素の属性とスクショを state/ に保存する（セレクタを決めるための下調べ用）。

使い方:
  uv run python scripts/inspect_page.py              各サイトのログイン画面を開くだけ
  uv run python scripts/inspect_page.py --login ID   そのサイトにログインし、ログイン後のページを保存する
  uv run python scripts/inspect_page.py --2fa ID CODE  --login のあと、メールで届いた確認コードを入れて
                                                     「このデバイスを記憶」付きでログイン状態を保存する
  uv run python scripts/inspect_page.py --site ID [URL ...]  state/<ID>.json のログイン状態で URL（省略時は search_urls の先頭）を開く

ログイン以外の入力・クリックはしない。入力欄の値は保存しない。ID とパスワードは表示しない。
"""
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

from spotjobs.browser import launch

# 入力欄は value を読まない（パスワードが残っている場合に備える）
JS = """() => [...document.querySelectorAll('form, input, button, select, a[href]')].slice(0, 300)
  .map(e => ({tag: e.tagName.toLowerCase(), id: e.id || null, name: e.getAttribute('name'),
              type: e.getAttribute('type'), cls: (typeof e.className === 'string' && e.className) || null,
              action: e.getAttribute('action'), href: e.getAttribute('href'),
              text: e.tagName === 'INPUT' ? '' : (e.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 60)}))"""

STATE = Path("state")
SITES = json.loads(Path("config/sites.json").read_text(encoding="utf-8"))["sites"]


def dump(page, label):
    data = {"final_url": page.url, "title": page.title(), "elements": page.evaluate(JS)}
    (STATE / f"inspect-{label}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (STATE / f"inspect-{label}.html").write_text(page.content(), encoding="utf-8")
    page.screenshot(path=str(STATE / f"inspect-{label}.png"), full_page=True)
    print(f"saved state/inspect-{label}.json ({len(data['elements'])} elements)")


def main(argv):
    STATE.mkdir(exist_ok=True)
    with launch({"chromium_path": "/usr/bin/chromium", "headless": True}) as browser:
        if argv[:1] == ["--login"]:
            site = next(s for s in SITES if s["id"] == argv[1])
            lg = site["login"]
            load_dotenv("secrets/credentials.env")
            user, pw = os.environ.get(lg["credential_env"]["id"]), os.environ.get(lg["credential_env"]["password"])
            if not user or not pw:
                sys.exit(f"credentials missing for site {site['id']}")
            ctx = browser.new_context()
            page = ctx.new_page()
            page.goto(lg["url"], wait_until="load", timeout=60000)
            page.fill(lg["id_selector"], user)
            page.fill(lg["password_selector"], pw)
            page.click(lg["submit_selector"])
            # 解析タグなどで networkidle にならないサイトがあるので、load のあと少し待つ
            page.wait_for_load_state("load", timeout=60000)
            time.sleep(5)
            ctx.storage_state(path=str(STATE / f"{site['id']}.json"))
            dump(page, f"{site['id']}-after-login")
            return
        if argv[:1] == ["--2fa"]:
            site = next(s for s in SITES if s["id"] == argv[1])
            tf = site["login"]["two_factor"]
            state = STATE / f"{site['id']}.json"
            ctx = browser.new_context(storage_state=str(state))
            page = ctx.new_page()
            page.goto(tf["url"], wait_until="load", timeout=60000)
            page.fill(tf["code_selector"], argv[2])
            if tf.get("remember_selector"):
                page.check(tf["remember_selector"])
            page.click(tf["submit_selector"])
            page.wait_for_load_state("load", timeout=60000)
            time.sleep(5)
            ctx.storage_state(path=str(state))
            dump(page, f"{site['id']}-after-2fa")
            return
        site_id = None
        if argv[:1] == ["--site"]:
            site_id, argv = argv[1], argv[2:]
        if argv:
            urls = argv
        elif site_id:  # URL を省くと、そのサイトの search_urls の先頭を開く
            urls = next(s for s in SITES if s["id"] == site_id)["search_urls"][:1]
        else:
            urls = [s["login"]["url"] for s in SITES if s.get("login", {}).get("url")]
        for i, url in enumerate(urls):
            if i:
                time.sleep(5)
            host = urlsplit(url).hostname
            state = STATE / f"{site_id}.json" if site_id else None
            ctx = browser.new_context(storage_state=str(state) if state and state.exists() else None)
            page = ctx.new_page()
            page.goto(url, wait_until="load", timeout=60000)
            dump(page, host + "-" + str(i))
            ctx.close()


main(sys.argv[1:])
