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
