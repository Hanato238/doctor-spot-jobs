"""ローカルの HTTP サーバーと /usr/bin/chromium で login / fetch を 1 回通す。起動できなければ skip。"""

import functools
import http.server
import logging
import threading

import pytest

from spotjobs import browser
from spotjobs.browser import Throttle

SECRET_ID, SECRET_PW = "doc-id-7731", "pw-S3cr3t!x"

SHOW_IF_LOGGED_IN = """<script>
if (document.cookie.includes('auth=1')) document.body.insertAdjacentHTML('afterbegin', '<div id="me">me</div>');
</script>"""

PAGES = {
    "login.html": f"""<html><body><form id="f">
<input id="id" name="id"><input id="pw" type="password" name="pw"><button id="go" type="submit">login</button>
</form><script>
document.getElementById('f').onsubmit = (e) => {{
  e.preventDefault();
  if (document.getElementById('pw').value === '{SECRET_PW}') {{ document.cookie = 'auth=1; path=/'; location = 'list1.html'; }}
}};
</script></body></html>""",
    "list1.html": f"""<html><body>{SHOW_IF_LOGGED_IN}
<ul><li class="item"><a class="d" href="detail1.html">1</a><button>応募</button></li>
<li class="item"><a class="d" href="/detail2.html">2</a></li></ul>
<a class="other" href="detail9.html">not an item</a><a class="next" href="list2.html">next</a></body></html>""",
    "list2.html": f"""<html><body>{SHOW_IF_LOGGED_IN}
<div class="item"><a class="d" href="detail3.html">3</a></div><div class="item"><a class="d" href="detail1.html">1</a></div>
<a class="next" href="list3.html">next</a></body></html>""",
    "list3.html": """<html><body><div class="item"><a class="d" href="detail4.html">4</a></div></body></html>""",
    **{f"detail{i}.html": f"<html><body><h1>job {i}</h1></body></html>" for i in range(1, 10)},
}


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("site")
    for name, html in PAGES.items():
        (root / name).write_text(html, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    handler.log_message = lambda *a, **k: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="module")
def chromium():
    try:
        with browser.launch({"chromium_path": "/usr/bin/chromium", "headless": True},
                            args=["--no-proxy-server"]) as b:
            yield b
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"chromium unavailable: {type(e).__name__}")


def site(base):
    return {"id": "local", "enabled": True,
            "login": {"url": f"{base}/login.html", "id_selector": "#id", "password_selector": "#pw",
                      "submit_selector": "#go", "logged_in_selector": "#me",
                      "credential_env": {"id": "LOCAL_ID", "password": "LOCAL_PW"}},
            "search_urls": [f"{base}/list1.html"], "list_item_selector": ".item", "detail_link_selector": "a.d",
            "next_page_selector": "a.next", "max_pages": 2, "min_interval_sec": 0}


def test_login_then_fetch(chromium, server, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    s = site(server)
    env = {"LOCAL_ID": SECRET_ID, "LOCAL_PW": SECRET_PW}
    ctx = browser.login(chromium, s, tmp_path, Throttle(0), env=env, timeout_ms=5000)
    assert ctx is not None
    assert (tmp_path / "local.json").exists()
    got = list(browser.fetch(ctx, s, Throttle(0), seen={f"{server}/detail2.html"}))
    ctx.close()
    # max_pages=2 なので list3 の detail4 は取らない。項目外のリンク・重複・取得済みは飛ばす
    assert [u for u, _ in got] == [f"{server}/detail1.html", f"{server}/detail3.html"]
    assert "job 1" in got[0][1]

    # 保存した storage_state で、ID とパスワード無しでもログインできる
    ctx2 = browser.login(chromium, s, tmp_path, Throttle(0), env={}, timeout_ms=5000)
    assert ctx2 is not None
    ctx2.close()
    assert SECRET_ID not in caplog.text and SECRET_PW not in caplog.text


def test_login_failure_leaves_screenshot(chromium, server, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    env = {"LOCAL_ID": SECRET_ID, "LOCAL_PW": "wrong-" + SECRET_PW}
    assert browser.login(chromium, site(server), tmp_path, Throttle(0), env=env, timeout_ms=1500) is None
    shots = list(tmp_path.glob("local-login-failed-*.png"))
    assert len(shots) == 1 and shots[0].stat().st_size > 0
    assert not (tmp_path / "local.json").exists()
    assert SECRET_ID not in caplog.text and SECRET_PW not in caplog.text
