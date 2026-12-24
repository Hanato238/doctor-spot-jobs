import csv
import json
import re

from spotjobs.sink import PLAN_COLUMNS, CsvSink, JsonSink, StdoutSink, fetched_urls, load_jobs, write_plan

COLS = ["url", "site", "passed", "score", "date", "work_type", "pay", "location", "specialties", "reasons"]


def job(url, score, passed, **ex):
    extracted = {"date": "2026-12-20", "work_type": "day", "hourly_pay": 12000, "daily_pay": None,
                 "area": "東京都", "facility_name": "架空病院", "specialties": ["内科", "外科"]}
    extracted.update(ex)
    return {"url": url, "site": "mrt", "fetched_at": "2026-12-10T08:00:00+09:00", "passed": passed,
            "score": score, "reasons": [{"kind": "bonus", "criterion": "pay", "detail": "高時給"},
                                        {"kind": "unknown", "criterion": "date", "detail": "不明"}],
            "extracted": extracted}


def test_upsert_and_types(tmp_path):
    s = JsonSink(tmp_path)
    s.write([job("u1", 5, True), job("u2", 1, False)])
    s.write([job("u1", 9, True), job("u3", 2, False)])
    raw = (tmp_path / "jobs.json").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert "架空病院" in raw.decode("utf-8")
    doc = json.loads(raw)
    assert doc["schema_version"] == 1
    assert re.search(r"\+09:00$", doc["generated_at"])
    assert [j["url"] for j in doc["jobs"]] == ["u1", "u2", "u3"]
    j1 = doc["jobs"][0]
    assert j1["score"] == 9 and j1["passed"] is True
    assert isinstance(j1["reasons"], list) and j1["extracted"]["daily_pay"] is None
    assert fetched_urls(tmp_path) == {"u1", "u2", "u3"}
    assert load_jobs(tmp_path / "none") == []
    assert not list(tmp_path.glob("*.tmp"))


def read(path):
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    return list(csv.reader(raw.decode("utf-8-sig").splitlines()))


def test_csv(tmp_path):
    JsonSink(tmp_path).write([job("u1", 3, True), job("u2", 8, False), job("u3", 10, True, hourly_pay=None, daily_pay=90000)])
    CsvSink(tmp_path, COLS).write([])
    allrows = read(tmp_path / "jobs.csv")
    assert allrows[0] == COLS
    assert len(allrows) == 4
    passed = read(tmp_path / "passed.csv")
    assert [r[0] for r in passed[1:]] == ["u3", "u1"]
    r = dict(zip(COLS, passed[1]))
    assert r["pay"] == "日給 90000 円"
    assert r["location"] == "東京都 架空病院"
    assert r["specialties"] == "内科、外科"
    assert r["reasons"] == "高時給; 不明"
    assert r["passed"] == "True" and r["score"] == "10"
    both = dict(zip(COLS, allrows[1]))
    assert both["pay"] == "時給 12000 円"


def test_column_order_and_none(tmp_path):
    JsonSink(tmp_path).write([job("u1", 1, True, work_type=None)])
    CsvSink(tmp_path, ["score", "url", "work_type"]).write([])
    rows = read(tmp_path / "jobs.csv")
    assert rows == [["score", "url", "work_type"], ["1", "u1", ""]]


def test_stdout(capsys):
    StdoutSink().write([job("u1", 1, True)])
    assert "u1" in capsys.readouterr().out


PLAN = {"today": "2027-01-01", "total_pay": 70000, "new_facility_count": 1, "new_facilities": ["新規"],
        "objective": 50000, "days": [
            {"date": "2027-01-02", "pay": 70000, "urls": ["u1", "u2"], "shifts": [
                {"url": "u1", "facility": "既存, 病院", "city": "北区", "start": "09:00", "end": "12:00",
                 "pay": 30000, "preferred": True, "new_facility": False},
                {"url": "u2", "facility": "新規", "city": None, "start": "13:00", "end": "17:00",
                 "pay": 40000, "preferred": False, "new_facility": True}]}]}


def test_write_plan(tmp_path):
    write_plan(tmp_path, PLAN)
    raw = (tmp_path / "plan.json").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    doc = json.loads(raw)
    assert doc["schema_version"] == 1 and re.search(r"\+09:00$", doc["generated_at"])
    assert doc["total_pay"] == 70000 and doc["days"][0]["shifts"][1]["city"] is None
    assert doc["days"][0]["shifts"][0]["new_facility"] is False
    rows = read(tmp_path / "plan.csv")
    assert rows[0] == PLAN_COLUMNS == ["date", "start", "end", "facility", "city", "pay", "preferred", "url", "new_facility"]
    assert rows[1] == ["2027-01-02", "09:00", "12:00", "既存, 病院", "北区", "30000", "True", "u1", "False"]
    assert rows[2][4] == "" and rows[2][8] == "True"
    assert not list(tmp_path.glob("*.tmp"))


def _embedded(html):
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
    assert m, "embedded JSON script not closed properly"
    return json.loads(m.group(1))


def test_write_html_embeds_data_safely(tmp_path):
    from spotjobs.sink import write_html

    evil = "</script><script>alert(1)</script><!--"
    jobs = [job("u1", 5, True, daily_pay=96000, hourly_pay=None, start_time="09:00", end_time="17:00",
                facility_name=evil, evidence=evil), job("u2", 1, False)]
    plan = {"total_pay": 96000, "new_facility_count": 1,
            "days": [{"date": "2026-12-20", "pay": 96000, "urls": ["u1"], "shifts": [
                {"url": "u1", "facility": evil, "city": "X", "work_type": "day", "start": "09:00", "end": "17:00",
                 "overnight": False, "pay": 96000, "preferred": False, "new_facility": True}]}]}
    write_html(tmp_path, jobs, plan)
    raw = (tmp_path / "report.html").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    html = raw.decode("utf-8")
    assert html.count("</script>") == 2  # data と本体の 2 つだけ
    doc = _embedded(html)
    assert len(doc["jobs"]) == 2 and doc["jobs"][0]["facility"] == evil
    assert doc["jobs"][0]["effective_hourly"] == 12000
    assert doc["plan"]["total_pay"] == 96000 and len(doc["plan"]["days"]) == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_report_job_prefecture_and_total_pay():
    from spotjobs.sink import _report_job

    a = _report_job(job("u1", 1, True, area="東京都北区", address="神奈川県横浜市"))
    assert a["prefecture"] == "東京都"
    b = _report_job(job("u2", 1, True, area=None, address="神奈川県横浜市中区1-1"))
    assert b["prefecture"] == "神奈川県"
    c = _report_job(job("u3", 1, True, area=None, address=None))
    assert c["prefecture"] is None
    # 時給 × 時間（8h）、日給があれば日給
    d = _report_job(job("u4", 1, True, hourly_pay=12000, start_time="09:00", end_time="17:00"))
    assert d["total_pay"] == 96000
    e = _report_job(job("u5", 1, True, hourly_pay=None, daily_pay=50000))
    assert e["total_pay"] == 50000
    assert _report_job(job("u6", 1, True))["total_pay"] is None


def test_write_html_prefecture_filter_and_config(tmp_path):
    from spotjobs.sink import write_html

    jobs = [job("u1", 1, True, area="東京都港区", city="港区"), job("u2", 1, True, area="大阪府大阪市"),
            job("u3", 1, True, area=None, address=None)]
    plan = {"total_pay": 0, "new_facility_count": 0, "days": []}
    cfg = {"prefectures": ["東京都"], "pay_filters": {"day": {"min_hourly": 10000}}}
    write_html(tmp_path, jobs, plan, cfg)
    doc = _embedded((tmp_path / "report.html").read_text(encoding="utf-8"))
    assert [j["url"] for j in doc["jobs"]] == ["u1"]
    assert doc["jobs"][0]["city"] == "港区"
    assert doc["config"] == {"prefectures": ["東京都"], "pay_filters": {"day": {"min_hourly": 10000}}, "crawl": [], "criteria": {}}
    # 空なら全件
    write_html(tmp_path, jobs, plan, {"prefectures": []})
    doc = _embedded((tmp_path / "report.html").read_text(encoding="utf-8"))
    assert len(doc["jobs"]) == 3 and doc["config"] == {"prefectures": [], "pay_filters": {}, "crawl": [], "criteria": {}}
    write_html(tmp_path, jobs, plan)
    assert len(_embedded((tmp_path / "report.html").read_text(encoding="utf-8"))["jobs"]) == 3


def test_prefecture_list_match():
    from spotjobs.sink import _prefecture

    assert _prefecture({"area": "太宰府市", "address": "福岡県太宰府市1-1"}) == "福岡県"
    assert _prefecture({"area": "太宰府市"}) is None
    assert _prefecture({"address": "〒123-4567 東京都足立区1-1"}) == "東京都"
    assert _prefecture({"address": "  1234567 神奈川県川崎市"}) == "神奈川県"
    assert _prefecture({"area": "京都府京都市"}) == "京都府"
    assert _prefecture({"area": "東京", "address": None}) is None


def test_write_html_embeds_crawl_and_criteria_without_secrets(tmp_path):
    from spotjobs import cli
    from spotjobs.sink import write_html

    site = {"id": "s", "name": "S", "enabled": True, "search_label": "東京", "search_urls": ["https://x/"],
            "max_pages": 2, "min_interval_sec": 3, "login": {"url": "https://x/login", "credential_env": {"id": "S_ID", "password": "S_PW"}}}
    off = dict(site, id="o", name="Off", enabled=False)
    cfg = {"app": {}, "sites": [site, off], "criteria": {"pay": {"mode": "required", "weight": 1, "min_hourly": 10000}}}
    rc = cli._report_cfg(cfg)
    write_html(tmp_path, [], {"total_pay": 0, "new_facility_count": 0, "days": []}, rc)
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    doc = _embedded(html)
    assert doc["config"]["criteria"]["pay"]["min_hourly"] == 10000
    assert doc["config"]["crawl"] == [{"name": "S", "search_label": "東京", "search_urls": ["https://x/"], "max_pages": 2, "min_interval_sec": 3}]
    assert "credential_env" not in html and "S_PW" not in html and "login" not in json.dumps(doc["config"]["crawl"])
