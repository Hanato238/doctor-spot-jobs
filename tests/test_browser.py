import logging
from datetime import datetime

from spotjobs import browser
from spotjobs.browser import (Throttle, failure_screenshot_path, read_credentials, resolve_links,
                              wait_seconds)
from spotjobs.config import load_config, missing_fetch_settings, missing_login_settings, select_sites

SECRET_ID, SECRET_PW = "doc-id-7731", "pw-S3cr3t!x"


def site(**over):
    s = {"id": "demo", "enabled": True,
         "login": {"url": "https://ex.test/login", "id_selector": "#id", "password_selector": "#pw",
                   "submit_selector": "#go", "logged_in_selector": "#me",
                   "credential_env": {"id": "DEMO_ID", "password": "DEMO_PW"}},
         "search_urls": ["https://ex.test/list"], "list_item_selector": ".item",
         "detail_link_selector": "a", "next_page_selector": "", "max_pages": 2, "min_interval_sec": 5}
    s.update(over)
    return s


def test_load_repo_config():
    cfg = load_config("config")
    assert cfg["app"]["llm_model"]
    assert {s["id"] for s in cfg["sites"]} >= {"mrt", "m3career"}
    for s in cfg["sites"]:
        assert "next_page_selector" in s


def test_missing_settings():
    assert missing_login_settings(site()) == []
    assert missing_fetch_settings(site()) == []
    s = site(search_urls=[], list_item_selector="")
    s["login"]["id_selector"] = ""
    assert missing_login_settings(s) == ["login.id_selector"]
    assert missing_fetch_settings(s) == ["search_urls", "list_item_selector"]
    assert missing_fetch_settings(site(next_page_selector="")) == []  # 任意項目


def test_select_sites():
    sites = [site(id="a"), site(id="b", enabled=False)]
    assert [s["id"] for s in select_sites(sites)] == ["a"]
    assert [s["id"] for s in select_sites(sites, "b")] == ["b"]
    assert select_sites(sites, "zzz") == []


def test_wait_seconds():
    assert wait_seconds(None, 100.0, 5) == 0
    assert wait_seconds(100.0, 102.0, 5) == 3.0
    assert wait_seconds(100.0, 106.0, 5) == 0


def test_throttle_waits_between_pages():
    now = [0.0]
    slept = []

    def sleep(d):
        slept.append(d)
        now[0] += d

    th = Throttle(5, clock=lambda: now[0], sleep=sleep)
    th.wait()
    now[0] += 1.5
    th.wait()
    now[0] += 7
    th.wait()
    assert slept == [3.5]


def test_read_credentials():
    assert read_credentials(site(), {"DEMO_ID": "u", "DEMO_PW": "p"}) == ("u", "p")
    assert read_credentials(site(), {"DEMO_ID": "u"}) is None
    assert read_credentials(site(), {}) is None


def test_resolve_links():
    got = resolve_links("https://ex.test/list?page=1",
                        ["/job/1", "job/2#top", "/job/1", "javascript:void(0)", None, "mailto:a@b", "/job/3"],
                        seen={"https://ex.test/job/3"})
    assert got == ["https://ex.test/job/1", "https://ex.test/job/2"]


def test_screenshot_name_has_no_credentials():
    p = failure_screenshot_path("state", "demo", datetime(2026, 12, 10, 8, 0, 0))
    assert p.name == "demo-login-failed-20261210T080000.png"


# ---- login を偽の Page で動かす（ブラウザ不要） ----------------------------

class FakeLocator:
    def __init__(self, page, sel):
        self.page, self.sel = page, sel
        self.first = self

    def wait_for(self, state, timeout):
        if self.sel not in self.page.visible:
            raise TimeoutError(f"waiting for {self.sel}")


class FakePage:
    def __init__(self, fill_error=False):
        self.visible, self.filled, self.shots = set(), {}, []
        self.fill_error = fill_error

    def goto(self, url, wait_until=None):
        pass

    def locator(self, sel):
        return FakeLocator(self, sel)

    def fill(self, sel, value, timeout=None):
        if self.fill_error:
            raise RuntimeError(f"fill {sel} with {value!r} failed")
        self.filled[sel] = value

    def click(self, sel, timeout=None):
        if self.filled.get("#pw") == SECRET_PW:
            self.visible.add("#me")

    def screenshot(self, path, full_page, mask):
        self.shots.append(path)

    def close(self):
        pass


class FakeContext:
    def __init__(self, page):
        self.page, self.saved, self.closed = page, None, False

    def new_page(self):
        return self.page

    def storage_state(self, path):
        self.saved = path

    def close(self):
        self.closed = True


class FakeBrowser:
    def __init__(self, page):
        self.page = page
        self.kwargs = None

    def new_context(self, **kw):
        self.kwargs = kw
        self.ctx = FakeContext(self.page)
        return self.ctx


ENV = {"DEMO_ID": SECRET_ID, "DEMO_PW": SECRET_PW}


def test_login_success_saves_state(tmp_path):
    b = FakeBrowser(FakePage())
    ctx = browser.login(b, site(), tmp_path, Throttle(0), env=ENV)
    assert ctx is b.ctx and ctx.saved == str(tmp_path / "demo.json")
    assert b.kwargs["storage_state"] is None


def test_login_uses_existing_state(tmp_path):
    (tmp_path / "demo.json").write_text("{}")
    page = FakePage()
    page.visible.add("#me")
    b = FakeBrowser(page)
    assert browser.login(b, site(), tmp_path, Throttle(0), env={}) is not None
    assert b.kwargs["storage_state"] == str(tmp_path / "demo.json")
    assert page.filled == {}


def test_login_missing_credentials_skips(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    page = FakePage()
    b = FakeBrowser(page)
    assert browser.login(b, site(), tmp_path, Throttle(0), env={}) is None
    assert b.ctx.closed and len(page.shots) == 1
    assert "credentials missing for site demo" in caplog.text
    assert "DEMO_ID" not in caplog.text and "DEMO_PW" not in caplog.text


def test_login_failure_never_logs_credentials(tmp_path, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    for page in (FakePage(fill_error=True), FakePage()):
        env = ENV if page.fill_error else {"DEMO_ID": SECRET_ID, "DEMO_PW": "wrong-" + SECRET_PW}
        assert browser.login(FakeBrowser(page), site(), tmp_path, Throttle(0), env=env) is None
        assert page.shots and all(SECRET_ID not in s and SECRET_PW not in s for s in page.shots)
    out = capsys.readouterr()
    for text in (caplog.text, out.out, out.err):
        assert SECRET_ID not in text and SECRET_PW not in text
    assert "RuntimeError" in caplog.text


def test_strip_query_params():
    f = browser.strip_query_params
    assert f("https://ex.test/j/1?pf=a&x=1&y=2", ["pf"]) == "https://ex.test/j/1?x=1&y=2"
    assert f("https://ex.test/j/1?pf=a", ["pf"]) == "https://ex.test/j/1"
    assert f("https://ex.test/j/1?x=1", ["pf"]) == "https://ex.test/j/1?x=1"
    assert f("https://ex.test/j/1?pf=a", []) == "https://ex.test/j/1?pf=a"


def test_resolve_links_drop_params_and_seen():
    got = resolve_links("https://ex.test/list", ["/j/1?pf=a", "/j/1?pf=b", "/j/2?pf=a&x=1", "/j/3?pf=z"],
                        seen={"https://ex.test/j/3?pf=old"}, drop_params=["pf"])
    assert got == ["https://ex.test/j/1", "https://ex.test/j/2?x=1"]


class _FakePage:
    def __init__(self, pages):
        self.pages, self.url, self.visited = pages, "", []

    def goto(self, url, wait_until=None):
        self.url = url
        self.visited.append(url)

    def close(self):
        pass


class _FakeContext:
    def __init__(self, page):
        self.page = page

    def new_page(self):
        return self.page


def test_collect_detail_urls_stops_at_limit(monkeypatch):
    pages = {f"https://ex.test/list{i}": [f"/j/{i}a", f"/j/{i}b"] for i in range(1, 4)}
    page = _FakePage(pages)
    monkeypatch.setattr(browser, "_list_hrefs", lambda p, s: pages[p.url])
    monkeypatch.setattr(browser, "_next_href", lambda p, sel: "/list" + str(int(p.url[-1]) + 1))
    s = site(search_urls=["https://ex.test/list1"], next_page_selector=".next", max_pages=3)
    th = Throttle(0, sleep=lambda d: None)
    got = browser.collect_detail_urls(_FakeContext(page), s, th, limit=3)
    assert got == ["https://ex.test/j/1a", "https://ex.test/j/1b", "https://ex.test/j/2a"]
    assert page.visited == ["https://ex.test/list1", "https://ex.test/list2"]
    page.visited.clear()
    assert len(browser.collect_detail_urls(_FakeContext(page), s, th)) == 6
