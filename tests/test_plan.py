import copy
import json
from datetime import date
from pathlib import Path

from spotjobs.plan import normalize_facility, plan

TODAY = date(2027, 1, 1)
CRIT = {"planning": {"facility_penalty_yen": 20000, "known_facilities": ["既存 病院"],
                     "min_gap_same_city_min": 30, "min_gap_other_min": 60}}


def job(url, facility, d, start, end, pay=None, hourly=None, city="北区", passed=True):
    return {"url": url, "passed": passed, "extracted": {
        "date": d, "start_time": start, "end_time": end, "daily_pay": pay, "hourly_pay": hourly,
        "facility_name": facility, "city": city, "work_type": "day"}}


def crit(**planning):
    c = copy.deepcopy(CRIT)
    c["planning"].update(planning)
    return c


def urls(p):
    return [u for d in p["days"] for u in d["urls"]]


def test_address_stands_in_for_missing_facility_name():
    a = job("a1", None, "2027-01-02", "09:00", "17:00", 50000)
    b = job("a2", None, "2027-01-03", "09:00", "17:00", 15000)
    for j in (a, b):
        j["extracted"]["address"] = "東京都日野市多摩平2-4-1"
    b["extracted"]["address"] = "東京都日野市多摩平２－４－１"  # 全角でも同じ施設
    p = plan([a, b], crit(), TODAY)
    assert sorted(urls(p)) == ["a1", "a2"] and p["new_facility_count"] == 1
    assert p["days"][0]["shifts"][0]["facility"] == "東京都日野市多摩平2-4-1"
    # 住所も無ければ URL ごとに別施設なので、15000 円の案件は 2 万円の減点に見合わず選ばない
    for j in (a, b):
        del j["extracted"]["address"]
    assert urls(plan([a, b], crit(), TODAY)) == ["a1"]


KNOWN = job("k1", "既存病院", "2027-01-02", "09:00", "17:00", 50000)


def test_new_facility_needs_penalty_or_more():
    # (a) 2 万円未満の上乗せなら施設を増やさない
    p = plan([KNOWN, job("n1", "新規クリニック", "2027-01-03", "09:00", "17:00", 19999)], CRIT, TODAY)
    assert urls(p) == ["k1"] and p["total_pay"] == 50000 and p["new_facility_count"] == 0
    assert p["objective"] == 50000
    # (b) 2 万円以上なら増やす（ちょうど 2 万円でも増やす）
    for pay in (20000, 30000):
        p = plan([KNOWN, job("n1", "新規クリニック", "2027-01-03", "09:00", "17:00", pay)], CRIT, TODAY)
        assert urls(p) == ["k1", "n1"] and p["new_facility_count"] == 1
        assert p["new_facilities"] == ["新規クリニック"]
        assert p["objective"] == 50000 + pay - 20000


def test_penalty_is_counted_once_per_facility_over_period():
    jobs = [KNOWN] + [job(f"n{i}", "新規クリニック", f"2027-01-0{i}", "09:00", "17:00", 12000) for i in (3, 4)]
    p = plan(jobs, CRIT, TODAY)  # 1 件 1.2 万円でも 2 件で 2.4 万円 >= 2 万円
    assert urls(p) == ["k1", "n3", "n4"] and p["new_facility_count"] == 1
    # 別々の施設が 1.5 万円ずつなら、どちらも増やさない
    jobs = [KNOWN, job("a", "新規A", "2027-01-03", "09:00", "17:00", 15000),
            job("b", "新規B", "2027-01-04", "09:00", "17:00", 15000)]
    assert urls(plan(jobs, CRIT, TODAY)) == ["k1"]


def test_known_facilities_are_not_counted():
    # (c) known_facilities の施設は少額でも数えずに使う。名前の空白・全角半角の違いは同一とみなす
    p = plan([job("k", "既存病院", "2027-01-03", "09:00", "10:00", 1000)], CRIT, TODAY)
    assert urls(p) == ["k"] and p["new_facility_count"] == 0
    assert p["days"][0]["shifts"][0]["new_facility"] is False
    assert normalize_facility("既存　病院") == normalize_facility("既存病院")
    p = plan([job("k", "既存病院", "2027-01-03", "09:00", "10:00", 1000)], crit(known_facilities=[]), TODAY)
    assert urls(p) == []


def test_gap_same_city_30_other_60_same_facility_0():
    # (d) 午前と午後で別施設。どちらも既存扱いにして間隔だけを見る
    c = crit(known_facilities=["A", "B"])
    am = job("am", "A", "2027-01-03", "09:00", "12:00", 30000, city="北区")

    def pm(start, city):
        return job("pm", "B", "2027-01-03", start, "17:00", 20000, city=city)

    assert urls(plan([am, pm("12:30", "北区")], c, TODAY)) == ["am", "pm"]
    assert urls(plan([am, pm("12:29", "北区")], c, TODAY)) == ["am"]
    assert urls(plan([am, pm("13:00", "川崎市")], c, TODAY)) == ["am", "pm"]
    assert urls(plan([am, pm("12:59", "川崎市")], c, TODAY)) == ["am"]
    assert urls(plan([am, pm("12:59", None)], c, TODAY)) == ["am"]  # 区市が不明なら別扱い
    same = job("pm", "A", "2027-01-03", "12:00", "17:00", 20000, city="川崎市")
    assert urls(plan([am, same], c, TODAY)) == ["am", "pm"]
    p = plan([am, pm("12:30", "北区")], c, TODAY)
    assert p["days"] == [{"date": "2027-01-03", "pay": 50000, "urls": ["am", "pm"], "shifts": p["days"][0]["shifts"]}]


def test_night_duty_overlaps_next_morning():
    # (e) 当直（17:00-翌9:00）と翌朝の勤務
    c = crit(known_facilities=["A", "B"])
    night = job("night", "A", "2027-01-03", "17:00", "09:00", 40000)
    p = plan([night, job("morning", "B", "2027-01-04", "08:00", "12:00", 30000)], c, TODAY)
    assert urls(p) == ["night"]
    assert p["days"][0]["shifts"][0]["overnight"] is True and p["days"][0]["shifts"][0]["end"] == "09:00"
    # 重ならなくても別施設なら間隔が要る（同じ区市 30 分）
    assert urls(plan([night, job("m", "B", "2027-01-04", "09:20", "12:00", 30000)], c, TODAY)) == ["night"]
    assert urls(plan([night, job("m", "B", "2027-01-04", "09:30", "12:00", 30000)], c, TODAY)) == ["night", "m"]
    # 同じ施設なら当直明けにそのまま続けてよい
    assert urls(plan([night, job("m", "A", "2027-01-04", "09:00", "12:00", 30000)], c, TODAY)) == ["night", "m"]
    # 給与の高い方を残す
    p = plan([night, job("m", "B", "2027-01-04", "08:00", "18:00", 60000)], c, TODAY)
    assert urls(p) == ["m"]


def test_criteria_values_change_result():
    # (f) penalty・known・間隔を変えると結果が変わる
    jobs = [KNOWN, job("n1", "新規クリニック", "2027-01-03", "09:00", "17:00", 15000)]
    assert urls(plan(jobs, CRIT, TODAY)) == ["k1"]
    assert urls(plan(jobs, crit(facility_penalty_yen=10000), TODAY)) == ["k1", "n1"]
    assert urls(plan(jobs, crit(known_facilities=["既存病院", "新規クリニック"]), TODAY)) == ["k1", "n1"]
    c = crit(known_facilities=["A", "B"])
    jobs = [job("am", "A", "2027-01-03", "09:00", "12:00", 30000),
            job("pm", "B", "2027-01-03", "12:15", "17:00", 20000)]
    assert urls(plan(jobs, c, TODAY)) == ["am"]
    c["planning"]["min_gap_same_city_min"] = 15
    assert urls(plan(jobs, c, TODAY)) == ["am", "pm"]


def test_eligibility_and_pay():
    jobs = [
        job("past", "既存病院", "2026-12-31", "09:00", "17:00", 99999),
        job("failed", "既存病院", "2027-01-05", "09:00", "17:00", 99999, passed=False),
        job("nopay", "既存病院", "2027-01-06", "09:00", "17:00"),
        job("notime", "既存病院", "2027-01-07", None, "17:00", 99999),
        job("hourly", "既存病院", "2027-01-08", "09:00", "13:30", hourly=10000),
        job("today", "既存病院", "2027-01-01", "09:00", "10:00", 1000),
    ]
    p = plan(jobs, CRIT, TODAY)
    assert urls(p) == ["today", "hourly"]
    assert p["candidates"] == 2
    assert p["days"][1]["pay"] == 45000  # 4.5 時間 x 1 万円
    assert p["today"] == "2027-01-01"


def test_overlap_in_same_facility_and_unknown_facility():
    c = crit(known_facilities=["A"])
    jobs = [job("x", "A", "2027-01-03", "09:00", "17:00", 30000),
            job("y", "A", "2027-01-03", "16:00", "20:00", 20000)]
    assert urls(plan(jobs, c, TODAY)) == ["x"]
    # 施設名が無い案件は案件ごとに新規として数える
    p = plan([job("u", None, "2027-01-03", "09:00", "17:00", 25000)], c, TODAY)
    assert urls(p) == ["u"] and p["new_facility_count"] == 1 and p["objective"] == 5000


def test_output_is_json_serializable_and_pure():
    jobs = [KNOWN, job("n1", "新規クリニック", "2027-01-03", "09:00", "17:00", 30000)]
    before = copy.deepcopy(jobs)
    p = plan(jobs, CRIT, TODAY)
    assert jobs == before
    assert json.loads(json.dumps(p, ensure_ascii=False)) == p
    s = p["days"][1]["shifts"][0]
    assert set(s) >= {"url", "facility", "city", "start", "end", "pay", "new_facility"}
    assert p["settings"]["facility_penalty_yen"] == 20000


def test_larger_input_runs():
    # 数百件・数十施設でも終わる
    jobs = []
    for i in range(300):
        d = date.fromordinal(TODAY.toordinal() + i % 60).isoformat()
        jobs.append(job(f"u{i}", f"施設{i % 40}", d, f"{8 + i % 10:02d}:00", f"{12 + i % 10:02d}:00",
                        10000 + (i * 37) % 30000, city=f"市{i % 5}"))
    p = plan(jobs, CRIT, TODAY)
    assert p["total_pay"] > 0


def test_shipped_planning_config():
    root = Path(__file__).resolve().parent.parent / "config"
    c = json.loads((root / "criteria.json").read_text(encoding="utf-8"))
    assert c["planning"] == {"facility_penalty_yen": 20000, "known_facilities": [],
                             "min_gap_same_city_min": 30, "min_gap_other_min": 60, "preferred_bonus_yen": 10000}
    assert plan([KNOWN], c, TODAY)["settings"]["facility_penalty_yen"] == 20000


def test_preferred_bonus_changes_choice():
    # 同じ時間帯の 2 件（既存施設）。給与は A が高く、B は優先業務（救急）
    a = job("a", "既存病院", "2027-01-05", "09:00", "17:00", 60000)
    b = job("b", "既存病院", "2027-01-05", "09:00", "17:00", 55000)
    b["extracted"]["duties"] = ["救急外来"]
    for bonus, want in ((0, ["a"]), (10000, ["b"])):
        c = crit(preferred_bonus_yen=bonus)
        c["duties"] = {"preferred": ["救急"]}
        p = plan([a, b], c, TODAY)
        assert urls(p) == want
        assert p["days"][0]["shifts"][0]["pay"] == (60000 if want == ["a"] else 55000)
        assert p["days"][0]["shifts"][0]["preferred"] is (want == ["b"])
        assert p["total_pay"] == (60000 if want == ["a"] else 55000)
