import csv
import json
import re

from spotjobs.sink import CsvSink, JsonSink, StdoutSink, fetched_urls, load_jobs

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
