"""案件の採点（純関数）。外部への依存も副作用も持たない。

extracted の形（extract の出力。未実装のため仮定。読めない項目は None）::

    date: "YYYY-MM-DD" | None          # 勤務日
    start_time, end_time: "HH:MM" | None
    work_type: "day" | "night_duty" | "home_call" | None   # 日勤 / 当直 / 宅直
    hourly_pay, daily_pay: int | None  # 円
    transport_provided: bool | None    # 交通費の支給
    facility_name: str | None
    area: str | None                   # 都道府県・市区町村など
    travel_min: int | None             # 自宅からの所要分
    specialties: list[str] | None
    duties: list[str] | None
    patient_count: int | None
    ambulance_per_month: int | None
    sleep_expected: bool | None        # 寝当直か
    evidence: str | None               # 本文の根拠（NG キーワード照合にも使う）

criteria の形: 条件名 -> {"mode": "required" | "bonus", "weight": int, ...条件の値}。
score_threshold はトップレベルの数値。条件が無い・値が空のものは評価しない。

判断:
- 項目が None のときは「不明」。required でも即 NG にせず、kind "unknown" の理由に残す。
- required: 満たさなければ required_ng（通過しない）。満たしても加点しない。
- bonus: すべてのチェックを満たせば weight を加点（kind "bonus"）。NG があれば加点なし。
- ng_keywords / ng_facilities が bonus のときは、該当すると weight を減点する（kind "penalty"）。
- 通過 = required_ng が無く、かつ score >= score_threshold。
"""

from datetime import date as _date

_WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
NG, UNKNOWN = "ng", "unknown"

# 各チェックは NG と不明だけを (状態, 日本語の説明) で返す。空なら満たす。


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
            wd = _WEEKDAYS[_date.fromisoformat(d).weekday()]
            if wd not in c["weekdays"]:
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
    for key, field, label in (("min_hourly", "hourly_pay", "時給"), ("min_daily", "daily_pay", "日給")):
        need = c.get(key)
        if need is None:
            continue
        v = e.get(field)
        if v is None:
            out.append((UNKNOWN, f"{label}が不明"))
        elif v < need:
            out.append((NG, f"{label} {v} 円 < {need} 円"))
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
    return _list_check(e, c, "specialties", "診療科")


def _duties(e, c):
    out = _list_check(e, c, "duties", "業務")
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
        if mode == "required":
            for d in ngs:
                has_ng = True
                reasons.append({"kind": "required_ng", "criterion": name, "detail": d})
        elif name in _NG_TYPE:
            if ngs:
                total -= weight
                reasons.append({"kind": "penalty", "criterion": name, "detail": f"{'; '.join(ngs)}（-{weight}）"})
        elif not results and _has_values(c):
            # チェックが NG も不明も返さず、条件が設定されている = 満たす
            total += weight
            reasons.append({"kind": "bonus", "criterion": name, "detail": f"条件を満たす（+{weight}）"})
    passed = not has_ng and total >= criteria.get("score_threshold", 0)
    return passed, total, reasons


_META = {"mode", "weight"}


def _has_values(c):
    return any(v not in (None, [], "", False) for k, v in c.items() if k not in _META)
