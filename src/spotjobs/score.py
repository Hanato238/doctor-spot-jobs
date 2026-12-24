"""案件の足切り（純関数）。外部への依存も副作用も持たない（祝日判定の jpholiday だけは任意で使う）。

役割は「受けられない案件を必須条件（required）で落とす」こと。passed は足切りを通ったか。
スコアは優先業務などの加点に使う程度で、どの案件を受けるかの最適化は plan.py が行う。

extracted の形（extract の出力。読めない項目は None）::

    date: "YYYY-MM-DD" | None          # 勤務日（当直は開始日）
    start_time, end_time: "HH:MM" | None   # end <= start なら翌日にまたがる
    work_type: "day" | "night_duty" | "home_call" | None   # 日勤 / 当直 / 宅直
    hourly_pay, daily_pay: int | None  # 円。本文に書かれた値だけ（計算しない）
    transport_provided: bool | None    # 交通費の支給
    facility_name: str | None
    area: str | None                   # 都道府県から（例「東京都北区」）
    city: str | None                   # 区市町村名（例「北区」「川崎市」）。plan の移動間隔に使う
    travel_min: int | None             # 自宅からの所要分
    specialties: list[str] | None
    requires_specialist: bool | None   # 応募条件に専門医資格が必要と明記されていれば True
    duties: list[str] | None
    patient_count: int | None
    patients_per_hour: int | None
    ambulance_per_month: int | None
    sleep_expected: bool | None        # 寝当直か
    evidence: str | None               # 本文の根拠（NG キーワード照合にも使う）

criteria の形: 条件名 -> {"mode": "required" | "bonus", "weight": int, ...条件の値}。
score_threshold はトップレベルの数値。条件が無い・値が null や空のものは評価しない（不明も出さない）。
planning など、ここに無い条件名は無視する。

条件ごとの値:
- availability: weekdays（"mon".."sun"）、holidays（true なら祝日は曜日に関係なく可）、
  time_ranges（空なら時間帯の制限なし）、available_dates、ng_dates（祝日でも NG）
- work_types: allowed
- pay: min_hourly、min_daily、transport_required（日給が分かれば時給の不明は出さない。逆も同じ）、
  ng_hourly_at_or_below（実質時給がこの額「以下」なら NG。実質時給は hourly_pay、無ければ daily_pay ÷
  勤務時間（日またぎは翌日まで、休憩は引かない）。求められなければ不明）
- location: areas（area に部分一致）、max_travel_min
- specialties: allowed、ng、ng_requires_specialist（true なら requires_specialist が True の案件を NG）
- duties: allowed、ng、preferred（duties のどれかに部分一致すれば weight を加点）、
  max_patients、ambulance_max、sleep_expected
- ng_keywords / ng_facilities: values

判断:
- 項目が None のときは「不明」。required でも即 NG にせず、kind "unknown" の理由に残す。
  ただし判定に使わない項目（preferred だけの duties、requires_specialist）の不明は出さない。
- required: 満たさなければ required_ng（通過しない）。満たしても加点しない。
  例外として preferred がある条件は、NG が無く preferred に当たれば weight を加点（kind "bonus"）。
- bonus: すべてのチェックを満たせば（preferred があれば当たることも含む）weight を加点。NG があれば加点なし。
- ng_keywords / ng_facilities が bonus のときは、該当すると weight を減点する（kind "penalty"）。
- 通過 = required_ng が無く、かつ score >= score_threshold。
"""

import logging
from datetime import date as _date

from spotjobs.jobmath import effective_hourly, matches_preferred

log = logging.getLogger(__name__)

_WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
NG, UNKNOWN = "ng", "unknown"
MISS, HIT = "miss", "hit"  # preferred に当たらない / 当たった（加点だけに使う）

# 各チェックは NG・不明・MISS・HIT を (状態, 日本語の説明) で返す。NG も不明も無ければ満たす。

_holiday_warned = False


def _is_holiday(d: _date) -> bool:
    """祝日か。jpholiday が無ければ祝日ではないとみなし、警告を 1 回だけ出す。"""
    global _holiday_warned
    try:
        import jpholiday
    except ImportError:
        if not _holiday_warned:
            log.warning("jpholiday is not installed; holidays are treated as normal days (uv add jpholiday)")
            _holiday_warned = True
        return False
    return bool(jpholiday.is_holiday(d))


def _hm(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def _availability(e, c):
    out = []
    d = e.get("date")
    if d is None:
        if c.get("weekdays") or c.get("available_dates") or c.get("ng_dates"):
            out.append((UNKNOWN, "勤務日が不明"))
    else:
        if d in (c.get("ng_dates") or []):
            out.append((NG, f"勤務日 {d} は NG 日"))
        if c.get("available_dates") and d not in c["available_dates"]:
            out.append((NG, f"勤務日 {d} は勤務可能日に無い"))
        if c.get("weekdays"):
            day = _date.fromisoformat(d)
            wd = _WEEKDAYS[day.weekday()]
            if wd not in c["weekdays"] and not (c.get("holidays") and _is_holiday(day)):
                out.append((NG, f"曜日 {wd} は勤務可能な曜日 {c['weekdays']} に無い"))
    ranges = c.get("time_ranges")
    if ranges:
        s, t = e.get("start_time"), e.get("end_time")
        if s is None or t is None:
            out.append((UNKNOWN, "勤務時間が不明"))
        elif not any(_hm(r["start"]) <= _hm(s) and _hm(t) <= _hm(r["end"]) for r in ranges):
            out.append((NG, f"勤務時間 {s}-{t} は勤務可能な時間帯に収まらない"))
    return out


def _work_types(e, c):
    allowed = c.get("allowed")
    if not allowed:
        return []
    v = e.get("work_type")
    if v is None:
        return [(UNKNOWN, "勤務形態が不明")]
    if v not in allowed:
        return [(NG, f"勤務形態 {v} は可とする {allowed} に無い")]
    return []


def _pay(e, c):
    out = []
    pays = (("min_hourly", "hourly_pay", "時給"), ("min_daily", "daily_pay", "日給"))
    any_known = any(e.get(field) is not None for _, field, _ in pays)
    need_any = any(c.get(key) is not None for key, _, _ in pays)
    if need_any and not any_known:
        out.append((UNKNOWN, "報酬が不明"))
    for key, field, label in pays:
        need, v = c.get(key), e.get(field)
        if need is not None and v is not None and v < need:
            out.append((NG, f"{label} {v} 円 < {need} 円"))
    floor = c.get("ng_hourly_at_or_below")
    if floor is not None:
        eff = effective_hourly(e)
        if eff is None:
            if not (need_any and not any_known):
                out.append((UNKNOWN, "実質時給が求められない"))
        elif eff[0] <= floor:
            out.append((NG, f"実質時給 {eff[0]:,.0f} 円（{eff[1]}）≤ {floor:,} 円"))
    if c.get("transport_required"):
        v = e.get("transport_provided")
        if v is None:
            out.append((UNKNOWN, "交通費の支給が不明"))
        elif not v:
            out.append((NG, "交通費が支給されない"))
    return out


def _location(e, c):
    out = []
    areas = c.get("areas")
    if areas:
        a = e.get("area")
        if a is None:
            out.append((UNKNOWN, "場所が不明"))
        elif not any(x in a for x in areas):
            out.append((NG, f"場所 {a} は対象エリア {areas} に無い"))
    mx = c.get("max_travel_min")
    if mx is not None:
        t = e.get("travel_min")
        if t is None:
            out.append((UNKNOWN, "所要時間が不明"))
        elif t > mx:
            out.append((NG, f"所要 {t} 分 > {mx} 分"))
    return out


def _list_check(e, c, field, label):
    out = []
    vals = e.get(field)
    if vals is None:
        if c.get("allowed") or c.get("ng"):
            out.append((UNKNOWN, f"{label}が不明"))
        return out
    hit = [v for v in vals if v in (c.get("ng") or [])]
    if hit:
        out.append((NG, f"NG の{label}を含む: {hit}"))
    if c.get("allowed") and not any(v in c["allowed"] for v in vals):
        out.append((NG, f"{label} {vals} に可とする {c['allowed']} が無い"))
    return out


def _specialties(e, c):
    out = _list_check(e, c, "specialties", "診療科")
    if c.get("ng_requires_specialist") and e.get("requires_specialist") is True:
        out.append((NG, "専門医資格が必要な案件"))
    return out


def _preferred(e, c, field, label):
    pref = c.get("preferred")
    if not pref:
        return []
    hit = matches_preferred(e.get(field), pref)
    if hit:
        return [(HIT, f"優先する{label} {hit} に当たる")]
    return [(MISS, f"優先する{label}に当たらない")]


def _duties(e, c):
    out = _list_check(e, c, "duties", "業務") + _preferred(e, c, "duties", "業務")
    for key, field, label, bad in (
        ("max_patients", "patient_count", "患者数", lambda v, n: v > n),
        ("ambulance_max", "ambulance_per_month", "救急車の台数", lambda v, n: v > n),
    ):
        need = c.get(key)
        if need is None:
            continue
        v = e.get(field)
        if v is None:
            out.append((UNKNOWN, f"{label}が不明"))
        elif bad(v, need):
            out.append((NG, f"{label} {v} > {need}"))
    want = c.get("sleep_expected")
    if want is not None:
        v = e.get("sleep_expected")
        if v is None:
            out.append((UNKNOWN, "寝当直かどうかが不明"))
        elif v != want:
            out.append((NG, f"寝当直 {v} が期待 {want} と異なる"))
    return out


def _ng_keywords(e, c):
    text = e.get("evidence")
    if text is None:
        return [(UNKNOWN, "本文の根拠が無く NG キーワードを確認できない")] if c.get("values") else []
    return [(NG, f"NG キーワード「{k}」を含む") for k in (c.get("values") or []) if k in text]


def _ng_facilities(e, c):
    name = e.get("facility_name")
    if name is None:
        return [(UNKNOWN, "施設名が不明")] if c.get("values") else []
    return [(NG, f"NG 施設「{k}」") for k in (c.get("values") or []) if k in name]


_CHECKS = {
    "availability": _availability,
    "work_types": _work_types,
    "pay": _pay,
    "location": _location,
    "specialties": _specialties,
    "duties": _duties,
    "ng_keywords": _ng_keywords,
    "ng_facilities": _ng_facilities,
}
_NG_TYPE = {"ng_keywords", "ng_facilities"}


def score(extracted: dict, criteria: dict) -> tuple[bool, int, list[dict]]:
    """(通過したか, スコア, 理由のリスト) を返す。理由は {"kind", "criterion", "detail"}。"""
    total = 0
    reasons = []
    has_ng = False
    for name, check in _CHECKS.items():
        c = criteria.get(name)
        if not isinstance(c, dict):
            continue
        mode, weight = c.get("mode", "required"), c.get("weight", 0)
        results = check(extracted, c)
        for st, detail in results:
            if st == UNKNOWN:
                reasons.append({"kind": "unknown", "criterion": name, "detail": detail})
        ngs = [d for st, d in results if st == NG]
        states = {st for st, _ in results}
        hits = [d for st, d in results if st == HIT]
        if mode == "required":
            for d in ngs:
                has_ng = True
                reasons.append({"kind": "required_ng", "criterion": name, "detail": d})
            if hits and not ngs:
                total += weight
                reasons.append({"kind": "bonus", "criterion": name, "detail": f"{'; '.join(hits)}（+{weight}）"})
        elif name in _NG_TYPE:
            if ngs:
                total -= weight
                reasons.append({"kind": "penalty", "criterion": name, "detail": f"{'; '.join(ngs)}（-{weight}）"})
        elif not (states & {NG, UNKNOWN, MISS}) and _has_values(c):
            # チェックが NG も不明も返さず、条件が設定されている = 満たす
            total += weight
            detail = "; ".join(hits) if hits else "条件を満たす"
            reasons.append({"kind": "bonus", "criterion": name, "detail": f"{detail}（+{weight}）"})
    passed = not has_ng and total >= criteria.get("score_threshold", 0)
    return passed, total, reasons


_META = {"mode", "weight"}


def _has_values(c):
    return any(v not in (None, [], "", False) for k, v in c.items() if k not in _META)
