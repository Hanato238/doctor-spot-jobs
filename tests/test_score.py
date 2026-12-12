import copy
import json
from pathlib import Path

from spotjobs.score import score

CRITERIA = {
    "availability": {"mode": "required", "weight": 0, "weekdays": ["sat", "sun"],
                     "time_ranges": [{"start": "08:00", "end": "20:00"}],
                     "available_dates": [], "ng_dates": ["2027-01-03"]},
    "work_types": {"mode": "required", "weight": 0, "allowed": ["day"]},
    "pay": {"mode": "required", "weight": 0, "min_hourly": 8000, "min_daily": 60000,
            "transport_required": False},
    "location": {"mode": "bonus", "weight": 3, "areas": ["架空県"], "max_travel_min": 60},
    "specialties": {"mode": "bonus", "weight": 3, "allowed": ["内科"], "ng": ["精神科"]},
    "duties": {"mode": "bonus", "weight": 4, "allowed": ["外来"], "ng": ["手術"],
               "max_patients": 40, "ambulance_max": 3, "sleep_expected": None},
    "ng_keywords": {"mode": "required", "weight": 0, "values": ["常勤希望"]},
    "ng_facilities": {"mode": "required", "weight": 0, "values": ["架空ng病院"]},
    "score_threshold": 5,
}

# 2027-01-09 は土曜
JOB = {
    "date": "2027-01-09", "start_time": "09:00", "end_time": "17:00", "work_type": "day",
    "hourly_pay": 9000, "daily_pay": 72000, "transport_provided": True,
    "facility_name": "架空クリニック", "area": "架空県架空市", "travel_min": 30,
    "specialties": ["内科"], "duties": ["外来"], "patient_count": 30,
    "ambulance_per_month": 1, "sleep_expected": None, "evidence": "外来診療のみ。",
}


def run(job=None, **changes):
    crit = copy.deepcopy(CRITERIA)
    for path, v in changes.items():
        cond, key = path.split("__")
        crit[cond][key] = v
    return score({**JOB, **(job or {})}, crit)


def kinds(reasons, kind):
    return [r for r in reasons if r["kind"] == kind]


def test_baseline_passes_with_bonus_score():
    passed, sc, reasons = score(JOB, CRITERIA)
    assert passed is True
    assert sc == 10
    assert not kinds(reasons, "required_ng")
    assert {r["criterion"] for r in kinds(reasons, "bonus")} == {"location", "specialties", "duties"}
    assert all(set(r) == {"kind", "criterion", "detail"} for r in reasons)


def test_pay_min_hourly_change_flips_result():
    assert run()[0] is True
    passed, sc, reasons = run(pay__min_hourly=10000)
    assert passed is False
    assert kinds(reasons, "required_ng")[0]["criterion"] == "pay"


def test_threshold_change_flips_result():
    assert run()[0] is True
    crit = copy.deepcopy(CRITERIA)
    crit["score_threshold"] = 11
    passed, sc, _ = score(JOB, crit)
    assert passed is False and sc == 10


def test_bonus_weight_changes_score():
    assert run()[1] == 10
    assert run(location__weight=10)[1] == 17


def test_bonus_values_change_score():
    _, sc, _ = run(specialties__allowed=["皮膚科"])
    assert sc == 7


def test_required_mode_switch_flips_result():
    job = {"area": "別の県"}
    # bonus のときは加点が減るだけ（10 -> 7 でも閾値 5 以上）
    assert run(job)[0] is True
    passed, _, reasons = run(job, location__mode="required")
    assert passed is False
    assert kinds(reasons, "required_ng")[0]["criterion"] == "location"


def test_weekday_and_ng_dates():
    assert run({"date": "2027-01-11"})[0] is False  # 月曜
    assert run(availability__weekdays=["mon"], job={"date": "2027-01-11"})[0] is True
    assert run({"date": "2027-01-03"})[0] is False
    assert run({"date": "2027-01-03"}, availability__ng_dates=[], availability__weekdays=["sun"])[0] is True


def test_time_range():
    assert run({"end_time": "22:00"})[0] is False
    assert run({"end_time": "22:00"}, availability__time_ranges=[{"start": "08:00", "end": "23:00"}])[0] is True


def test_work_type_allowed():
    assert run({"work_type": "night_duty"})[0] is False
    assert run({"work_type": "night_duty"}, work_types__allowed=["day", "night_duty"])[0] is True


def test_ng_keyword_and_facility():
    assert run({"evidence": "常勤希望の方"})[0] is False
    assert run({"evidence": "常勤希望の方"}, ng_keywords__values=[])[0] is True
    assert run({"facility_name": "架空ng病院"})[0] is False
    assert run({"facility_name": "架空ng病院"}, ng_facilities__values=[])[0] is True


def test_ng_keyword_bonus_mode_is_penalty():
    passed, sc, reasons = run({"evidence": "常勤希望"}, ng_keywords__mode="bonus", ng_keywords__weight=6)
    assert passed is False  # 10 - 6 = 4 < 5
    assert sc == 4
    assert kinds(reasons, "penalty")


def test_ng_specialty_and_duties_limits():
    _, sc, _ = run({"specialties": ["内科", "精神科"]})
    assert sc == 7
    _, sc, _ = run({"patient_count": 50})
    assert sc == 6
    _, sc, _ = run({"patient_count": 50}, duties__max_patients=60)
    assert sc == 10


def test_sleep_expected_criterion():
    assert run({"sleep_expected": False})[1] == 10  # 基準では条件なし
    _, sc, _ = run({"sleep_expected": False}, duties__sleep_expected=True)
    assert sc == 6
    _, sc, _ = run({"sleep_expected": True}, duties__sleep_expected=True)
    assert sc == 10


def test_none_is_unknown_not_ng():
    passed, sc, reasons = run({"hourly_pay": None, "daily_pay": None})
    assert passed is True
    assert not kinds(reasons, "required_ng")
    assert {r["criterion"] for r in kinds(reasons, "unknown")} == {"pay"}


def test_unknown_bonus_gives_no_points():
    _, sc, reasons = run({"area": None, "travel_min": None})
    assert sc == 7
    assert any(r["criterion"] == "location" for r in kinds(reasons, "unknown"))


def test_missing_condition_is_skipped():
    crit = {"score_threshold": 0}
    passed, sc, reasons = score(JOB, crit)
    assert (passed, sc, reasons) == (True, 0, [])


def test_does_not_mutate_inputs():
    j, c = copy.deepcopy(JOB), copy.deepcopy(CRITERIA)
    score(j, c)
    assert j == JOB and c == CRITERIA


def test_shipped_config_is_valid_and_usable():
    root = Path(__file__).resolve().parent.parent / "config"
    crit = json.loads((root / "criteria.json").read_text(encoding="utf-8"))
    sites = json.loads((root / "sites.json").read_text(encoding="utf-8"))
    json.loads((root / "app.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in sites["sites"]] == ["mrt", "m3career", "plusmedic"]
    passed, _, _ = score(JOB, crit)
    assert isinstance(passed, bool)


# --- ユーザーの実条件に合わせた足切り ---

from spotjobs import score as score_mod  # noqa: E402


def test_holiday_allows_any_weekday(monkeypatch):
    thu = {"date": "2027-01-14"}  # 木曜
    monkeypatch.setattr(score_mod, "_is_holiday", lambda d: d.isoformat() == "2027-01-14")
    assert run(thu)[0] is False  # holidays 未設定なら曜日で落ちる
    assert run(thu, availability__holidays=True)[0] is True
    assert run({"date": "2027-01-15"}, availability__holidays=True)[0] is False  # 金曜・祝日でない
    # 祝日でも ng_dates は NG
    assert run(thu, availability__holidays=True, availability__ng_dates=["2027-01-14"])[0] is False


def test_holiday_without_jpholiday_is_normal_day(monkeypatch, caplog):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **kw):
        if name == "jpholiday":
            raise ImportError(name)
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    monkeypatch.setattr(score_mod, "_holiday_warned", False)
    from datetime import date

    assert score_mod._is_holiday(date(2027, 1, 1)) is False
    assert score_mod._is_holiday(date(2027, 1, 1)) is False
    assert len([r for r in caplog.records if "jpholiday" in r.getMessage()]) == 1


def test_empty_time_ranges_means_no_limit():
    passed, _, reasons = run({"start_time": "17:00", "end_time": "09:00"}, availability__time_ranges=[])
    assert passed is True
    assert not [r for r in reasons if r["criterion"] == "availability"]


def test_null_conditions_are_not_judged():
    _, _, reasons = run({"hourly_pay": None, "daily_pay": 10, "travel_min": None},
                        pay__min_hourly=None, pay__min_daily=None, location__max_travel_min=None)
    assert not [r for r in reasons if r["criterion"] == "pay"]
    assert not [r for r in reasons if r["criterion"] == "location" and r["kind"] == "unknown"]


def test_daily_pay_known_suppresses_hourly_unknown():
    passed, _, reasons = run({"hourly_pay": None, "daily_pay": 72000})
    assert passed is True
    assert not [r for r in reasons if r["criterion"] == "pay"]


def test_requires_specialist_is_ng():
    assert run({"requires_specialist": True})[0] is True  # 設定が無ければ見ない
    passed, _, reasons = run({"requires_specialist": True}, specialties__mode="required",
                             specialties__ng_requires_specialist=True)
    assert passed is False
    assert kinds(reasons, "required_ng")[0]["criterion"] == "specialties"
    for v in (False, None):
        passed, _, reasons = run({"requires_specialist": v}, specialties__mode="required",
                                 specialties__ng_requires_specialist=True)
        assert passed is True and not [r for r in reasons if r["criterion"] == "specialties"]


def test_preferred_duties_add_weight_in_required_mode():
    crit = {"duties": {"mode": "required", "weight": 3, "preferred": ["救急", "コンタクト"],
                       "allowed": [], "ng": []}, "score_threshold": 0}
    passed, sc, reasons = score({**JOB, "duties": ["救急外来"]}, crit)
    assert (passed, sc) == (True, 3)
    assert "救急" in kinds(reasons, "bonus")[0]["detail"]
    assert score({**JOB, "duties": ["コンタクトレンズ診療"]}, crit)[1] == 3
    passed, sc, reasons = score({**JOB, "duties": ["外来"]}, crit)
    assert (passed, sc, reasons) == (True, 0, [])
    assert score({**JOB, "duties": None}, crit) == (True, 0, [])  # 不明も出さない
    crit["duties"]["weight"] = 5
    assert score({**JOB, "duties": ["救急外来"]}, crit)[1] == 5


def test_preferred_duties_in_bonus_mode_require_hit():
    _, sc, _ = run({"duties": ["外来"]}, duties__preferred=["救急"])
    assert sc == 6  # 外来だけでは duties の加点なし
    _, sc, _ = run({"duties": ["外来", "救急"]}, duties__preferred=["救急"])
    assert sc == 10


def test_shipped_criteria_matches_user_conditions(monkeypatch):
    root = Path(__file__).resolve().parent.parent / "config"
    crit = json.loads((root / "criteria.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(score_mod, "_is_holiday", lambda d: False)
    base = {**JOB, "date": "2027-01-09", "area": "東京都北区", "duties": ["外来"],
            "specialties": ["皮膚科"], "hourly_pay": 9000, "daily_pay": None, "requires_specialist": None}
    passed, sc, reasons = score(base, crit)
    assert (passed, sc) == (True, 0) and not kinds(reasons, "required_ng")
    assert score({**base, "date": "2027-01-14"}, crit)[0] is False  # 木曜
    assert score({**base, "work_type": "home_call"}, crit)[0] is False
    assert score({**base, "work_type": "night_duty", "start_time": "17:00", "end_time": "09:00"}, crit)[0] is True
    assert score({**base, "area": "千葉県"}, crit)[0] is False
    assert score({**base, "hourly_pay": 8000}, crit)[0] is False  # 8,000 円以下は足切り
    assert score({**base, "requires_specialist": True}, crit)[0] is False
    assert score({**base, "duties": ["上部内視鏡"]}, crit)[1] == 3
    monkeypatch.setattr(score_mod, "_is_holiday", lambda d: True)
    assert score({**base, "date": "2027-01-14"}, crit)[0] is True  # 祝日の木曜
