import copy

from spotjobs.jobmath import effective_hourly
from spotjobs.score import score

CRIT = {"pay": {"mode": "required", "weight": 0, "ng_hourly_at_or_below": 8000}, "score_threshold": 0}


def ng(e, crit=CRIT):
    passed, _, reasons = score(e, crit)
    return not passed, reasons


def test_effective_hourly_sources():
    assert effective_hourly({"hourly_pay": 9000})[0] == 9000
    # 時給があれば日給より優先
    assert effective_hourly({"hourly_pay": 9000, "daily_pay": 10, "start_time": "09:00", "end_time": "17:00"})[0] == 9000
    assert effective_hourly({"daily_pay": 80000, "start_time": "09:00", "end_time": "17:00"})[0] == 10000
    # 日またぎ: 17:00-翌 09:00 = 16 時間
    assert effective_hourly({"daily_pay": 160000, "start_time": "17:00", "end_time": "09:00"})[0] == 10000
    assert effective_hourly({"daily_pay": 80000}) is None
    assert effective_hourly({"start_time": "09:00", "end_time": "17:00"}) is None


def test_boundary_8000_is_ng_8001_ok():
    assert ng({"hourly_pay": 8000})[0] is True
    assert ng({"hourly_pay": 8001})[0] is False
    assert ng({"daily_pay": 64000, "start_time": "09:00", "end_time": "17:00"})[0] is True
    assert ng({"daily_pay": 64008, "start_time": "09:00", "end_time": "17:00"})[0] is False


def test_detail_shows_calculation():
    bad, reasons = ng({"daily_pay": 75000, "start_time": "08:00", "end_time": "18:00"})
    d = reasons[0]["detail"]
    assert bad and reasons[0]["kind"] == "required_ng"
    assert "7,500" in d and "75,000" in d and "10 時間" in d and "8,000" in d


def test_unknown_does_not_cut():
    bad, reasons = ng({"daily_pay": 75000})
    assert not bad and reasons[0]["kind"] == "unknown" and reasons[0]["criterion"] == "pay"


def test_criteria_change_flips():
    e = {"hourly_pay": 9000}
    assert ng(e)[0] is False
    c = copy.deepcopy(CRIT)
    c["pay"]["ng_hourly_at_or_below"] = 10000
    assert ng(e, c)[0] is True
    c["pay"]["ng_hourly_at_or_below"] = None
    assert ng({"hourly_pay": 1}, c)[0] is False
