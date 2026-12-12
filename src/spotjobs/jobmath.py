"""score.py と plan.py が共有する案件の計算（純関数）。"""

from datetime import datetime, time, timedelta


def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def work_minutes(start_time, end_time) -> int | None:
    """勤務時間（分）。end <= start は翌日まで。休憩は分からないので引かない。読めなければ None。"""
    if not start_time or not end_time:
        return None
    try:
        day = datetime(2000, 1, 1)
        start = datetime.combine(day, time(*_hm(start_time)))
        end = datetime.combine(day, time(*_hm(end_time)))
    except (ValueError, TypeError):
        return None
    if end <= start:
        end += timedelta(days=1)
    return int((end - start).total_seconds() // 60)


def total_pay(e: dict, minutes: int | None) -> int | None:
    """1 勤務の給与合計。daily_pay、無ければ hourly_pay × 分 / 60（円未満切り捨て）。"""
    if e.get("daily_pay") is not None:
        return int(e["daily_pay"])
    if e.get("hourly_pay") is not None and minutes is not None:
        return int(e["hourly_pay"] * minutes // 60)
    return None


def effective_hourly(e: dict) -> tuple[float, str] | None:
    """実質時給と計算方法の説明。hourly_pay があればそれ。無ければ daily_pay ÷ 勤務時間。求められなければ None。"""
    if e.get("hourly_pay") is not None:
        v = e["hourly_pay"]
        return float(v), f"時給 {v:,} 円"
    minutes = work_minutes(e.get("start_time"), e.get("end_time"))
    if e.get("daily_pay") is not None and minutes:
        hours = minutes / 60
        v = e["daily_pay"] / hours
        return v, f"日給 {e['daily_pay']:,} 円 ÷ {hours:g} 時間 = {v:,.0f} 円"
    return None


def matches_preferred(duties, preferred) -> list[str]:
    """duties のどれかに部分一致した preferred の語（優先業務の判定）。"""
    return [p for p in preferred or [] if any(p in v for v in duties or [])]
