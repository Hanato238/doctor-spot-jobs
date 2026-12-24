"""ログインと案件ページの取得（Playwright の sync API）。

サイト上で行う操作はログインフォームの入力と送信だけ。ページ送りもリンク先 URL への遷移で行い、
応募・お気に入りなどのボタンは押さない。

ID とパスワードはログ・例外メッセージ・ファイル名に出さない。Playwright の例外は
メッセージに入力値やセレクタを含みうるので、ログには例外の型名だけを出す。
"""

import logging
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from spotjobs.sink import JST

log = logging.getLogger(__name__)

LOGIN_TIMEOUT_MS = 15000
CHECK_TIMEOUT_MS = 3000


# ---- 純関数 -------------------------------------------------------------

def wait_seconds(last: float | None, now: float, interval: float) -> float:
    """前回ページを開いた時刻 last から interval 秒あけるために、あと何秒待つか。"""
    if last is None:
        return 0.0
    return max(0.0, last + interval - now)


def read_credentials(site: dict, env=None) -> tuple[str, str] | None:
    """credential_env の環境変数から (ID, パスワード)。どちらか欠けたら None。"""
    env = os.environ if env is None else env
    names = (site.get("login") or {}).get("credential_env") or {}
    user, pw = env.get(names.get("id") or ""), env.get(names.get("password") or "")
    if not user or not pw:
        return None
    return user, pw


def state_path(state_dir, site_id: str) -> Path:
    return Path(state_dir) / f"{site_id}.json"


def failure_screenshot_path(state_dir, site_id: str, now: datetime | None = None) -> Path:
    ts = (now or datetime.now(JST)).strftime("%Y%m%dT%H%M%S")
    return Path(state_dir) / f"{site_id}-login-failed-{ts}.png"


def strip_query_params(url: str, names) -> str:
    """クエリから names のパラメータを除く。他のパラメータと順序は保ち、全部消えたら ? も消す。"""
    names = set(names or ())
    if not names:
        return url
    parts = urlsplit(url)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    kept = [(k, v) for k, v in pairs if k not in names]
    if len(kept) == len(pairs):
        return url
    return urlunsplit(parts._replace(query=urlencode(kept)))


def resolve_links(base_url: str, hrefs, seen=(), drop_params=()) -> list[str]:
    """href を絶対 URL にし、drop_params のクエリを除いたうえで、http(s) 以外・重複・取得済み（seen）を除く。
    順番は保つ。seen も同じ正規化をかけて比べる。"""
    out, skip = [], {strip_query_params(u, drop_params) for u in seen}
    for h in hrefs:
        if not h:
            continue
        url = urljoin(base_url, h.strip()).split("#", 1)[0]
        if urlsplit(url).scheme not in ("http", "https"):
            continue
        url = strip_query_params(url, drop_params)
        if url in skip:
            continue
        skip.add(url)
        out.append(url)
    return out


# ---- 間隔の管理 ----------------------------------------------------------

class Throttle:
    """ページを開く間隔を interval 秒以上あける（time.monotonic で計る）。"""

    def __init__(self, interval: float, clock=time.monotonic, sleep=time.sleep):
        self.interval = float(interval or 0)
        self.clock, self.sleep = clock, sleep
        self.last: float | None = None

    def wait(self) -> None:
        d = wait_seconds(self.last, self.clock(), self.interval)
        if d > 0:
            self.sleep(d)
        self.last = self.clock()

    def goto(self, page, url: str) -> None:
        self.wait()
        page.goto(url, wait_until="domcontentloaded")


# ---- Playwright --------------------------------------------------------

@contextmanager
def launch(app: dict, **launch_kwargs):
    """config/app.json の chromium_path と headless で Chromium を起動する。"""
    from playwright.sync_api import sync_playwright

    # コンテナの ~/.config は node が書けず、Chromium が crashpad の準備で落ちる。
    # 設定とキャッシュの置き場を一時ディレクトリに向ける。
    xdg = Path(tempfile.gettempdir()) / "spotjobs-chromium"
    env = {**os.environ, "XDG_CONFIG_HOME": str(xdg / "config"), "XDG_CACHE_HOME": str(xdg / "cache")}
    launch_kwargs.setdefault("env", env)
    # 同梱の node は libatomic.so.1 が無いコンテナで起動できないので、システムの node を使う。
    if "PLAYWRIGHT_NODEJS_PATH" not in os.environ and shutil.which("node"):
        os.environ["PLAYWRIGHT_NODEJS_PATH"] = shutil.which("node")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=app.get("chromium_path") or None,
            headless=bool(app.get("headless", True)),
            **launch_kwargs,
        )
        try:
            yield browser
        finally:
            browser.close()


def _present(page, selector: str, timeout_ms: int) -> bool:
    # ログアウト用のフォームなど、ログイン中にだけ DOM にある非表示の要素も目印に使えるよう attached で見る
    try:
        page.locator(selector).first.wait_for(state="attached", timeout=timeout_ms)
        return True
    except Exception:
        return False


def _screenshot(page, site: dict, state_dir) -> None:
    login = site.get("login") or {}
    path = failure_screenshot_path(state_dir, site["id"])
    mask = [page.locator(s) for s in (login.get("id_selector"), login.get("password_selector")) if s]
    try:
        page.screenshot(path=str(path), full_page=True, mask=mask)
        log.warning("site %s: screenshot saved to %s", site["id"], path)
    except Exception as e:
        log.warning("site %s: screenshot failed (%s)", site["id"], type(e).__name__)


def login(browser, site: dict, state_dir, throttle: Throttle, env=None,
          timeout_ms: int = LOGIN_TIMEOUT_MS):
    """ログイン済みの BrowserContext を返す。失敗したら None（呼び出し側はそのサイトを飛ばす）。

    storage_state があれば使い、最初のページで logged_in_selector が見えればそのまま使う。
    見えなければ ID とパスワードを入力して送信する。成功したら storage_state を保存する。
    """
    sid, lg = site["id"], site["login"]
    Path(state_dir).mkdir(parents=True, exist_ok=True)
    sp = state_path(state_dir, sid)
    context = browser.new_context(storage_state=str(sp) if sp.exists() else None)
    page = context.new_page()
    ok = False
    try:
        check_url = (site.get("search_urls") or [None])[0] or lg["url"]
        throttle.goto(page, check_url)
        if _present(page, lg["logged_in_selector"], CHECK_TIMEOUT_MS):
            log.info("site %s: logged in with saved state", sid)
            ok = True
        else:
            creds = read_credentials(site, env)
            if creds is None:
                log.warning("credentials missing for site %s", sid)
            else:
                throttle.goto(page, lg["url"])
                page.fill(lg["id_selector"], creds[0], timeout=timeout_ms)
                page.fill(lg["password_selector"], creds[1], timeout=timeout_ms)
                creds = None
                throttle.wait()
                page.click(lg["submit_selector"], timeout=timeout_ms)
                ok = _present(page, lg["logged_in_selector"], timeout_ms)
                if not ok:
                    log.warning("site %s: login failed (logged_in_selector not found)", sid)
    except Exception as e:
        log.warning("site %s: login failed (%s)", sid, type(e).__name__)
        ok = False
    if ok:
        context.storage_state(path=str(sp))
        page.close()
        return context
    _screenshot(page, site, state_dir)
    context.close()
    return None


def _list_hrefs(page, site: dict) -> list[str]:
    items = page.locator(site["list_item_selector"])
    hrefs = []
    for i in range(items.count()):
        links = items.nth(i).locator(site["detail_link_selector"])
        for j in range(links.count()):
            hrefs.append(links.nth(j).get_attribute("href"))
    return hrefs


def _next_href(page, selector: str) -> str | None:
    loc = page.locator(selector)
    if loc.count() == 0:
        return None
    return loc.first.get_attribute("href")


def collect_detail_urls(context, site: dict, throttle: Throttle, seen=(), limit: int | None = None) -> list[str]:
    """search_urls を順に開き、max_pages まで次ページのリンクをたどって詳細 URL を集める。
    limit 件集まったら巡回をやめ、limit 件に切る。"""
    page = context.new_page()
    urls: list[str] = []
    max_pages = max(1, int(site.get("max_pages") or 1))
    next_sel = site.get("next_page_selector") or ""
    drop = site.get("drop_query_params") or []
    try:
        for search_url in site.get("search_urls") or []:
            if limit is not None and len(urls) >= limit:
                break
            url, visited = search_url, set()
            for n in range(max_pages):
                if not url or url in visited:
                    break
                visited.add(url)
                try:
                    throttle.goto(page, url)
                except Exception as e:
                    log.warning("site %s: list page failed %s (%s)", site["id"], url, type(e).__name__)
                    break
                urls += resolve_links(page.url, _list_hrefs(page, site), set(seen) | set(urls), drop)
                if limit is not None and len(urls) >= limit:
                    break
                if not next_sel or n + 1 >= max_pages:
                    break
                nxt = resolve_links(page.url, [_next_href(page, next_sel)])
                url = nxt[0] if nxt else None
    finally:
        page.close()
    return urls if limit is None else urls[:limit]


def fetch(context, site: dict, throttle: Throttle, seen=(), limit: int | None = None):
    """取得済み（seen）を除いた詳細ページを (url, html) で 1 件ずつ返す。失敗した URL は飛ばす。"""
    urls = collect_detail_urls(context, site, throttle, seen, limit)
    log.info("site %s: %d new detail pages", site["id"], len(urls))
    page = context.new_page()
    try:
        for url in urls:
            try:
                throttle.goto(page, url)
                html = page.content()
            except Exception as e:
                log.warning("site %s: detail page failed %s (%s)", site["id"], url, type(e).__name__)
                continue
            yield url, html
    finally:
        page.close()
