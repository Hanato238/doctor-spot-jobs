"""結果の書き出し。正本は jobs.json、CSV は jobs.json から作る閲覧用。"""

import csv
import json
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

from . import jobmath
from .report_template import TEMPLATE

SCHEMA_VERSION = 1
JST = timezone(timedelta(hours=9))


class Sink(Protocol):
    def write(self, records: list[dict]) -> None: ...


def now_iso() -> str:
    return datetime.now(JST).isoformat(timespec="seconds")


def _atomic_write(path: Path, data: str, encoding: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def load_jobs(output_dir) -> list[dict]:
    """前回までの jobs.json の jobs。無ければ空。"""
    path = Path(output_dir) / "jobs.json"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("jobs", [])


def fetched_urls(output_dir) -> set[str]:
    return {j["url"] for j in load_jobs(output_dir)}


class JsonSink:
    def __init__(self, output_dir):
        self.path = Path(output_dir) / "jobs.json"

    def write(self, records: list[dict]) -> None:
        jobs = {j["url"]: j for j in load_jobs(self.path.parent)}
        for r in records:
            jobs[r["url"]] = r  # 既存は更新（位置は保つ）、無ければ末尾に追加
        doc = {"schema_version": SCHEMA_VERSION, "generated_at": now_iso(), "jobs": list(jobs.values())}
        _atomic_write(self.path, json.dumps(doc, ensure_ascii=False, indent=2) + "\n", "utf-8")


def _join(v, sep):
    return sep.join(str(x) for x in v)


def _pay(e):
    parts = []
    if e.get("hourly_pay") is not None:
        parts.append(f"時給 {e['hourly_pay']} 円")
    if e.get("daily_pay") is not None:
        parts.append(f"日給 {e['daily_pay']} 円")
    return " / ".join(parts)


def _location(e):
    return " ".join(str(x) for x in (e.get("area"), e.get("facility_name")) if x)


def _cell(job: dict, col: str):
    e = job.get("extracted") or {}
    if col == "pay":
        v = _pay(e)
    elif col == "location":
        v = _location(e)
    elif col == "reasons":
        v = "; ".join(str(r.get("detail")) for r in job.get("reasons") or [])
    elif col in job:
        v = job[col]
    else:
        v = e.get(col)
    if v is None:
        return ""
    if isinstance(v, list):
        return _join(v, "、")
    return v


class CsvSink:
    def __init__(self, output_dir, csv_columns: list[str]):
        self.dir = Path(output_dir)
        self.columns = list(csv_columns)

    def _dump(self, name: str, jobs: list[dict]) -> None:
        import io

        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(self.columns)
        for j in jobs:
            w.writerow([_cell(j, c) for c in self.columns])
        _atomic_write(self.dir / name, buf.getvalue(), "utf-8-sig")

    def write(self, records: list[dict] | None = None) -> None:
        """records は使わず、jobs.json の全件から作り直す。"""
        jobs = load_jobs(self.dir)
        self._dump("jobs.csv", jobs)
        passed = [j for j in jobs if j.get("passed")]
        passed.sort(key=lambda j: j.get("score") or 0, reverse=True)
        self._dump("passed.csv", passed)


PLAN_COLUMNS = ["date", "start", "end", "facility", "city", "pay", "preferred", "url", "new_facility"]


def write_plan(output_dir, plan: dict) -> None:
    """plan.json（型を保った JSON）と plan.csv（BOM 付き UTF-8、1 行 1 勤務、日付順）を作り直す。"""
    import io

    d = Path(output_dir)
    doc = {"schema_version": SCHEMA_VERSION, "generated_at": now_iso(), **plan}
    _atomic_write(d / "plan.json", json.dumps(doc, ensure_ascii=False, indent=2) + "\n", "utf-8")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(PLAN_COLUMNS)
    for day in plan.get("days", []):
        for s in day.get("shifts", []):
            row = {**s, "date": day["date"]}
            w.writerow(["" if row.get(c) is None else row.get(c) for c in PLAN_COLUMNS])
    _atomic_write(d / "plan.csv", buf.getvalue(), "utf-8-sig")


PREFECTURES = (
    "北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 "
    "岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 "
    "福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県"
).split()
_POSTAL_RE = re.compile(r"^\s*(?:〒\s*)?\d{3}[-ー−‐]?\d{4}\s*")


def _prefecture(e: dict) -> str | None:
    """都道府県。area、無ければ address の先頭が 47 都道府県のどれかに一致したもの。読めなければ None。"""
    for key in ("area", "address"):
        v = _POSTAL_RE.sub("", (e.get(key) or "").strip()).strip()
        for p in PREFECTURES:
            if v.startswith(p):
                return p
    return None


def _report_job(j: dict) -> dict:
    e = j.get("extracted") or {}
    eff = jobmath.effective_hourly(e)
    minutes = jobmath.work_minutes(e.get("start_time"), e.get("end_time"))
    return {
        "url": j.get("url"), "site": j.get("site"), "passed": bool(j.get("passed")), "score": j.get("score"),
        "reasons": [{"kind": r.get("kind"), "criterion": r.get("criterion"), "detail": r.get("detail")}
                    for r in j.get("reasons") or []],
        "date": e.get("date"), "start": e.get("start_time"), "end": e.get("end_time"),
        "work_type": e.get("work_type"), "hourly_pay": e.get("hourly_pay"), "daily_pay": e.get("daily_pay"),
        "effective_hourly": round(eff[0]) if eff else None,
        "facility": e.get("facility_name"), "area": e.get("area"),
        "prefecture": _prefecture(e), "city": e.get("city"), "total_pay": jobmath.total_pay(e, minutes),
        "specialties": e.get("specialties") or [], "duties": e.get("duties") or [],
        "evidence": e.get("evidence"),
    }


def write_html(output_dir, jobs: list[dict], plan: dict, report_cfg: dict | None = None) -> None:
    """report.html（単一ファイル・外部リソース無し）を作り直す。データは JSON として埋め込む。
    report_cfg: prefectures（空なら全件。指定時は都道府県が読めない案件も隠す）、pay_filters（金額欄の初期値）。"""
    cfg = report_cfg or {}
    prefs = list(cfg.get("prefectures") or [])
    rows = [_report_job(j) for j in jobs]
    if prefs:
        rows = [r for r in rows if r["prefecture"] in prefs]
    data = {
        "generated_at": now_iso(),
        "today": datetime.now(JST).date().isoformat(),
        "jobs": rows,
        "config": {"prefectures": prefs, "pay_filters": cfg.get("pay_filters") or {},
                   "crawl": cfg.get("crawl") or [], "criteria": cfg.get("criteria") or {}},
        "plan": {k: plan.get(k) for k in ("total_pay", "new_facility_count", "days")},
    }
    # 案件本文由来の文字列が </script> や <!-- で script を抜けないようにする
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = TEMPLATE.replace("__DATA__", blob)
    _atomic_write(Path(output_dir) / "report.html", html, "utf-8")


class StdoutSink:
    """--dry-run 用。ファイルには書かない。"""

    def write(self, records: list[dict]) -> None:
        print(json.dumps(records, ensure_ascii=False, indent=2))
