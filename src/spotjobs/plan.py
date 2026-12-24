"""勤務日程の最適化（純関数）。外部への依存も副作用も持たない。

目的: 足切りを通った案件（jobs.json の passed）から、今日以降に受ける勤務の組み合わせを選ぶ。

目的関数::

    （給与合計 + preferred_bonus_yen × 優先業務の勤務数）− facility_penalty_yen × （選んだ勤務の施設のうち known_facilities に無いものの数）

新しい施設を 1 つ増やすのは、それで給与合計が facility_penalty_yen 以上増えるときだけになる
（ちょうど同額のときは給与の多い方を採る）。施設の数え方は期間全体で 1 施設 1 回。

制約:
- 全期間で勤務の時間帯が重ならない。end <= start の案件は翌日にまたがる（当直）とみなし、
  当直と翌朝の勤務の重なりも検査する。
- 前の勤務の終了から次の勤務の開始まで、同じ施設なら 0 分（重ならなければよい）、
  別施設で同じ区市（city）なら min_gap_same_city_min 分、別の区市または区市が不明なら min_gap_other_min 分あける。

対象: passed が true で、date >= today、date・start_time・end_time・給与が揃う案件。
給与は daily_pay、無ければ hourly_pay × 勤務時間（分 / 60、円未満切り捨て）。
優先業務は criteria の duties.preferred に部分一致する業務を持つ案件（score と同じ判定）。出力の pay は実際の給与のまま。
facility_name が無い案件は、address（番地までの住所）を施設名の代わりに使う（応募まで施設名を伏せるサイトがあるため）。
どちらも無い案件は、案件 URL ごとに別の施設として扱う（必ず新規として数える）。
施設の同一判定は施設名（または住所）を NFKC 正規化して空白を除き、小文字にしたもの。
known_facilities にも住所を書ける。

解法（厳密解ではない）:
1. 使ってよい新規施設の集合 F を決めると、known と F の施設の案件だけで最適な勤務列は
   重み付き区間スケジューリングで厳密に求まる。全案件を終了時刻順に並べ、
   best[j] = pay[j] + max(0, max{best[i] : end[i] + gap(i, j) <= start[j]}) の DP を解く。
   gap は前後の 2 件だけで決まり、終了順に並べた列で隣り合う 2 件が離れていれば全体も重ならない。
   日をまたぐ当直も絶対時刻で扱うので、前後の日の干渉も一括で解ける。
2. F を空から始め、「1 施設を足す」「1 施設を外す」「1 施設を入れ替える」のうち
   (目的関数, 給与合計) が最も良くなる手を採り、改善が止まるまで繰り返す（貪欲法 + 局所探索）。
   F のうち実際に勤務を選ばなかった施設は数えない。
"""

import bisect
import unicodedata
from datetime import date as _date
from datetime import datetime, time, timedelta

from spotjobs.jobmath import matches_preferred, total_pay

DEFAULTS = {
    "facility_penalty_yen": 20000,
    "known_facilities": [],
    "min_gap_same_city_min": 30,
    "min_gap_other_min": 60,
    "preferred_bonus_yen": 0,
}


def normalize_facility(name: str) -> str:
    return "".join(unicodedata.normalize("NFKC", name).split()).lower()


def _settings(criteria: dict) -> dict:
    p = {**DEFAULTS, **{k: v for k, v in (criteria.get("planning") or {}).items() if v is not None}}
    p["known"] = {normalize_facility(x) for x in p["known_facilities"] or []}
    return p


def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def _shift(job: dict, today: _date, preferred=None) -> dict | None:
    """計画に使える勤務に変換する。使えなければ None。"""
    if not job.get("passed"):
        return None
    e = job.get("extracted") or {}
    d, s, t = e.get("date"), e.get("start_time"), e.get("end_time")
    if not (d and s and t):
        return None
    try:
        day = _date.fromisoformat(d)
        start = datetime.combine(day, time(*_hm(s)))
        end = datetime.combine(day, time(*_hm(t)))
    except (ValueError, TypeError):
        return None
    if day < today:
        return None
    if end <= start:
        end += timedelta(days=1)
    minutes = int((end - start).total_seconds() // 60)
    pay = total_pay(e, minutes)
    if pay is None:
        return None
    name = e.get("facility_name") or e.get("address")
    key = normalize_facility(name) if name else f"?{job.get('url')}"
    return {"url": job.get("url"), "date": d, "start": start, "end": end, "pay": int(pay),
            "facility": name, "facility_key": key, "city": e.get("city"),
            "work_type": e.get("work_type"),
            "preferred": bool(matches_preferred(e.get("duties"), preferred))}


def _gap(a: dict, b: dict, p: dict) -> timedelta:
    if a["facility_key"] == b["facility_key"]:
        return timedelta(0)
    if a["city"] and b["city"] and normalize_facility(a["city"]) == normalize_facility(b["city"]):
        return timedelta(minutes=p["min_gap_same_city_min"])
    return timedelta(minutes=p["min_gap_other_min"])


def _schedule(shifts: list[dict], p: dict) -> tuple[int, list[dict]]:
    """終了時刻順に並んだ shifts から、間隔制約を満たし給与合計が最大の勤務列を返す。"""
    n = len(shifts)
    if n == 0:
        return 0, []
    max_gap = timedelta(minutes=max(p["min_gap_same_city_min"], p["min_gap_other_min"], 0))
    ends = [x["end"] for x in shifts]
    best = [0] * n
    parent = [-1] * n
    pref = [(0, -1)] * n  # (best[0..i] の最大, その添字)
    for j, x in enumerate(shifts):
        # end + max_gap <= start の案件は間隔を見なくても必ず前に置ける
        k = bisect.bisect_right(ends, x["start"] - max_gap, 0, j)
        cand, arg = pref[k - 1] if k > 0 else (0, -1)
        for i in range(k, j):
            y = shifts[i]
            if y["end"] + _gap(y, x, p) <= x["start"] and best[i] > cand:
                cand, arg = best[i], i
        best[j] = x["pay"] + x["bonus"] + cand
        parent[j] = arg
        prev = pref[j - 1] if j > 0 else (0, -1)
        pref[j] = (best[j], j) if best[j] > prev[0] else prev
    total, j = pref[n - 1]
    chosen = []
    while j != -1:
        chosen.append(shifts[j])
        j = parent[j]
    chosen.reverse()
    return total, chosen


def _evaluate(shifts, allowed_new: frozenset, p):
    pool = [x for x in shifts if x["facility_key"] in p["known"] or x["facility_key"] in allowed_new]
    _, chosen = _schedule(pool, p)
    pay = sum(x["pay"] for x in chosen)
    bonus = sum(x["bonus"] for x in chosen)
    new = {x["facility_key"] for x in chosen if x["facility_key"] not in p["known"]}
    objective = pay + bonus - p["facility_penalty_yen"] * len(new)
    return (objective, pay), chosen, new


def plan(jobs: list[dict], criteria: dict, today: _date) -> dict:
    """勤務日程を作る。返り値は JSON にそのまま書ける dict。"""
    p = _settings(criteria)
    preferred = (criteria.get("duties") or {}).get("preferred")
    shifts = [s for s in (_shift(j, today, preferred) for j in jobs) if s is not None]
    for x in shifts:
        x["bonus"] = p["preferred_bonus_yen"] if x["preferred"] else 0
    shifts.sort(key=lambda x: (x["end"], x["start"], x["url"] or ""))
    candidates = sorted({x["facility_key"] for x in shifts} - p["known"])

    current = frozenset()
    score, chosen, new = _evaluate(shifts, current, p)
    while True:
        moves = [current | {f} for f in candidates if f not in current]
        moves += [current - {f} for f in sorted(current)]
        moves += [(current - {a}) | {b} for a in sorted(current) for b in candidates if b not in current]
        best_move = None
        for m in moves:
            r = _evaluate(shifts, frozenset(m), p)
            if r[0] > score and (best_move is None or r[0] > best_move[1][0]):
                best_move = (frozenset(m), r)
        if best_move is None:
            break
        score, chosen, new = best_move[1]
        current = frozenset(new)  # 使わなかった施設は F から外す

    days: dict[str, dict] = {}
    for x in chosen:
        d = days.setdefault(x["date"], {"date": x["date"], "pay": 0, "urls": [], "shifts": []})
        d["pay"] += x["pay"]
        d["urls"].append(x["url"])
        d["shifts"].append({
            "url": x["url"], "facility": x["facility"], "city": x["city"], "work_type": x["work_type"],
            "start": x["start"].strftime("%H:%M"), "end": x["end"].strftime("%H:%M"),
            "overnight": x["end"].date() > x["start"].date(), "pay": x["pay"],
            "preferred": x["preferred"], "new_facility": x["facility_key"] not in p["known"],
        })
    facilities = {}
    for x in chosen:
        facilities.setdefault(x["facility_key"], x["facility"] or x["url"])
    return {
        "today": today.isoformat(),
        "settings": {k: p[k] for k in DEFAULTS},
        "candidates": len(shifts),
        "total_pay": score[1],
        "new_facility_count": len(new),
        "new_facilities": [facilities[k] for k in sorted(new)],
        "objective": score[0],
        "days": [days[k] for k in sorted(days)],
    }
