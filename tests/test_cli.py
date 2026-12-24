import json
import shutil
from contextlib import contextmanager

import pytest

from spotjobs import browser, cli, extract

SECRET_ID, SECRET_PW = "doc-id-7731", "pw-S3cr3t!x"

# 2099-01-03 は土曜（plan の対象を今日以降に限るため、遠い先の日付にする）
EXTRACTED = {"date": "2099-01-03", "start_time": "09:00", "end_time": "17:00", "work_type": "day",
             "hourly_pay": 12000, "daily_pay": None, "transport_provided": True, "facility_name": "架空病院",
             "area": "東京都", "travel_min": 30, "specialties": ["内科"], "duties": ["外来"],
             "patient_count": 20, "ambulance_per_month": 0, "sleep_expected": None, "evidence": "外来"}


def make_config(tmp_path, configured=True):
    d = tmp_path / "config"
    shutil.copytree("config", d)
    app = json.loads((d / "app.json").read_text(encoding="utf-8"))
    app["output_dir"] = str(tmp_path / "out")
    (d / "app.json").write_text(json.dumps(app), encoding="utf-8")
    sites = json.loads((d / "sites.json").read_text(encoding="utf-8"))
    for s in sites["sites"]:  # 実設定の値に依存しないよう、全サイトのセレクタを空にしてから組み立てる
        s["login"].update(id_selector="", password_selector="", submit_selector="", logged_in_selector="")
        s.update(search_urls=[], list_item_selector="", detail_link_selector="")
    if configured:
        s = sites["sites"][0]
        s["login"].update(id_selector="#id", password_selector="#pw", submit_selector="#go", logged_in_selector="#me")
        s.update(search_urls=["https://ex.test/list"], list_item_selector=".item", detail_link_selector="a")
    (d / "sites.json").write_text(json.dumps(sites, ensure_ascii=False), encoding="utf-8")
    return d


class Ctx:
    closed = False

    def close(self):
        self.closed = True


@pytest.fixture
def fake_browser(monkeypatch):
    calls = {"login": [], "launch": 0}

    @contextmanager
    def launch(app, **kw):
        calls["launch"] += 1
        yield object()

    def login(b, site, state_dir, throttle, env=None):
        calls["login"].append(site["id"])
        assert browser.read_credentials(site) == (SECRET_ID, SECRET_PW)
        return Ctx()

    def fetch(ctx, site, throttle, seen=(), limit=None):
        yield "https://ex.test/job/1", "<p>ok</p>"
        yield "https://ex.test/job/2", "<p>broken</p>"

    def fake_extract(html, client, model, **kw):
        if "broken" in html:
            raise ValueError("no tool_use")
        return dict(EXTRACTED)

    monkeypatch.setattr(browser, "launch", launch)
    monkeypatch.setattr(browser, "login", login)
    monkeypatch.setattr(browser, "fetch", fetch)
    monkeypatch.setattr(extract, "extract", fake_extract)
    monkeypatch.setattr(cli, "_make_client", lambda *a, **k: object())
    for k in ("MRT_LOGIN_ID", "MRT_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    return calls


def env_file(tmp_path):
    p = tmp_path / "credentials.env"
    p.write_text(f"MRT_LOGIN_ID={SECRET_ID}\nMRT_PASSWORD={SECRET_PW}\n", encoding="utf-8")
    return str(p)


def test_dry_run_prints_and_writes_nothing(tmp_path, fake_browser, capsys):
    cfg = make_config(tmp_path)
    rc = cli.main(["--config-dir", str(cfg), "--state-dir", str(tmp_path / "state"),
                   "--env-file", env_file(tmp_path), "run", "--dry-run", "--site", "mrt"])
    assert rc == 0
    out = capsys.readouterr()
    doc = json.loads(out.out)
    records = doc["records"]
    assert [r["url"] for r in records] == ["https://ex.test/job/1"]
    assert doc["plan"]["days"][0]["urls"] == ["https://ex.test/job/1"]
    r = records[0]
    assert r["site"] == "mrt" and isinstance(r["score"], int) and isinstance(r["passed"], bool)
    assert r["fetched_at"].endswith("+09:00") and isinstance(r["reasons"], list)
    assert not (tmp_path / "out").exists()  # report.html も書かれない
    assert "fetched=2" in out.err and "extract_failed=1" in out.err and "records=1" in out.err
    assert fake_browser["login"] == ["mrt"]
    for text in (out.out, out.err):
        assert SECRET_ID not in text and SECRET_PW not in text


def test_run_writes_json_and_csv(tmp_path, fake_browser, capsys):
    cfg = make_config(tmp_path)
    cli.main(["--config-dir", str(cfg), "--state-dir", str(tmp_path / "state"),
              "--env-file", env_file(tmp_path), "run", "--site", "mrt"])
    doc = json.loads((tmp_path / "out" / "jobs.json").read_text(encoding="utf-8"))
    assert [j["url"] for j in doc["jobs"]] == ["https://ex.test/job/1"]
    assert (tmp_path / "out" / "jobs.csv").exists() and (tmp_path / "out" / "passed.csv").exists()
    plan_doc = json.loads((tmp_path / "out" / "plan.json").read_text(encoding="utf-8"))
    assert plan_doc["total_pay"] == 96000  # 時給 12000 円 x 8 時間
    assert (tmp_path / "out" / "plan.csv").exists()
    for f in (tmp_path / "out").iterdir():
        text = f.read_text(encoding="utf-8-sig")
        assert SECRET_ID not in text and SECRET_PW not in text


def test_unconfigured_sites_are_skipped_without_browser(tmp_path, fake_browser, capsys, caplog):
    cfg = make_config(tmp_path, configured=False)
    rc = cli.main(["--config-dir", str(cfg), "--env-file", "", "run", "--dry-run"])
    assert rc == 0
    assert fake_browser["launch"] == 0
    err = capsys.readouterr().err
    assert "sites_skipped=3" in err and "records=0" in err
    assert "not configured" in caplog.text


def test_unknown_site(tmp_path, fake_browser):
    cfg = make_config(tmp_path)
    assert cli.main(["--config-dir", str(cfg), "run", "--site", "nope"]) == 2


def test_login_command(tmp_path, fake_browser, capsys):
    cfg = make_config(tmp_path)
    rc = cli.main(["--config-dir", str(cfg), "--state-dir", str(tmp_path / "state"),
                   "--env-file", env_file(tmp_path), "login", "mrt"])
    out = capsys.readouterr()
    assert rc == 0 and out.out.strip() == "login ok: mrt"
    assert SECRET_PW not in out.out + out.err


def test_login_command_unconfigured(tmp_path, fake_browser, capsys):
    cfg = make_config(tmp_path, configured=False)
    rc = cli.main(["--config-dir", str(cfg), "--env-file", "", "login", "mrt"])
    assert rc == 1 and capsys.readouterr().out.strip() == "login failed: mrt"


def test_plan_command_rebuilds_without_browser(tmp_path, fake_browser, capsys):
    cfg = make_config(tmp_path)
    cli.main(["--config-dir", str(cfg), "--state-dir", str(tmp_path / "state"),
              "--env-file", env_file(tmp_path), "run", "--site", "mrt"])
    (tmp_path / "out" / "plan.json").unlink()
    launches = fake_browser["launch"]
    capsys.readouterr()
    assert cli.main(["--config-dir", str(cfg), "--env-file", "", "plan", "--dry-run"]) == 0
    out = capsys.readouterr()
    assert json.loads(out.out)["total_pay"] == 96000 and "plan_shifts=1" in out.err
    assert not (tmp_path / "out" / "plan.json").exists()
    assert cli.main(["--config-dir", str(cfg), "--env-file", "", "plan"]) == 0
    assert (tmp_path / "out" / "plan.json").exists() and (tmp_path / "out" / "plan.csv").exists()
    assert (tmp_path / "out" / "report.html").exists()
    assert fake_browser["launch"] == launches
