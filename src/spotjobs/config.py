"""config/ の JSON を読む。条件や URL はすべてここから渡し、コードに直書きしない。"""

import json
from pathlib import Path

APP_DEFAULTS = {
    "output_dir": "output",
    "csv_columns": [],
    "chromium_path": "/usr/bin/chromium",
    "headless": True,
    "llm_model": "claude-sonnet-5-5",
    "llm_backend": "anthropic",
    "agy_model": None,
    "agy_effort": "low",
    "agy_timeout_sec": 180,
}


def _read(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_config(config_dir) -> dict:
    """{"app": {...}, "criteria": {...}, "sites": [...]} を返す。app は既定値で補う。"""
    d = Path(config_dir)
    app = {**APP_DEFAULTS, **_read(d / "app.json")}
    criteria = _read(d / "criteria.json")
    sites = _read(d / "sites.json").get("sites", [])
    return {"app": app, "criteria": criteria, "sites": sites}


LOGIN_KEYS = ("url", "id_selector", "password_selector", "submit_selector", "logged_in_selector")
FETCH_KEYS = ("search_urls", "list_item_selector", "detail_link_selector")


def missing_login_settings(site: dict) -> list[str]:
    """ログインに必要で未設定の項目名（例: "login.id_selector"）。"""
    login = site.get("login") or {}
    return [f"login.{k}" for k in LOGIN_KEYS if not login.get(k)]


def missing_fetch_settings(site: dict) -> list[str]:
    """案件の取得に必要で未設定の項目名。next_page_selector は任意なので含めない。"""
    return [k for k in FETCH_KEYS if not site.get(k)]


def select_sites(sites: list[dict], site_id: str | None = None) -> list[dict]:
    """enabled なサイト。site_id を指定したらそれだけ（enabled でなくても選ぶ）。"""
    if site_id:
        return [s for s in sites if s.get("id") == site_id]
    return [s for s in sites if s.get("enabled", True)]
