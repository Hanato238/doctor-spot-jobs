"""結果の書き出し。正本は jobs.json、CSV は jobs.json から作る閲覧用。"""

import csv
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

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


class StdoutSink:
    """--dry-run 用。ファイルには書かない。"""

    def write(self, records: list[dict]) -> None:
        print(json.dumps(records, ensure_ascii=False, indent=2))
