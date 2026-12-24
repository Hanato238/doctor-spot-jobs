from pathlib import Path
from types import SimpleNamespace

import json

import pytest

from spotjobs.extract import KEYS, SCHEMA, extract, html_to_text, normalize

HTML = (Path(__file__).parent / "fixtures" / "job_sample.html").read_text(encoding="utf-8")


class FakeClient:
    def __init__(self, payload, stop_reason="end_turn"):
        self.calls = []
        self._payload = payload
        self._stop = stop_reason
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        text = self._payload if isinstance(self._payload, str) else json.dumps(self._payload)
        thinking = SimpleNamespace(type="thinking", thinking="...")
        return SimpleNamespace(content=[thinking, SimpleNamespace(type="text", text=text)],
                               stop_reason=self._stop)


def test_html_to_text_drops_noise():
    t = html_to_text(HTML)
    assert "架空クリニック" in t and "時給 9,000 円" in t
    for bad in ("SECRET_SCRIPT_TOKEN", "color: red", "マイページ", "サイトヘッダー", "フッター", "abc123"):
        assert bad not in t


def test_text_json_to_dict():
    full = {k: None for k in KEYS}
    full.update(date="2027-01-09", work_type="day", hourly_pay=9000, specialties=["内科"],
                transport_provided=True, sleep_expected=False)
    c = FakeClient(full)
    r = extract(HTML, c, "model-x")
    assert r == full
    call = c.calls[0]
    assert call["model"] == "model-x"
    assert "tools" not in call and "tool_choice" not in call
    assert call["output_config"] == {"format": {"type": "json_schema", "schema": SCHEMA}, "effort": "low"}


def test_missing_keys_extra_keys_and_bad_types():
    r = extract(HTML, FakeClient({"hourly_pay": 9000, "daily_pay": "高い", "work_type": "foo", "zzz": 1}), "m")
    assert set(r) == set(KEYS)
    assert r["hourly_pay"] == 9000
    assert r["daily_pay"] is None and r["work_type"] is None and r["date"] is None


def test_schema_is_strict():
    assert SCHEMA["additionalProperties"] is False
    assert SCHEMA["required"] == KEYS


def test_no_text_block_raises():
    c = FakeClient({})
    c.messages = SimpleNamespace(create=lambda **kw: SimpleNamespace(content=[], stop_reason="end_turn"))
    with pytest.raises(ValueError):
        extract(HTML, c, "m")


def test_broken_json_raises():
    with pytest.raises(ValueError):
        extract(HTML, FakeClient("{not json"), "m")


@pytest.mark.parametrize("reason", ["refusal", "max_tokens"])
def test_bad_stop_reason_raises(reason):
    with pytest.raises(ValueError, match=reason):
        extract(HTML, FakeClient({}, stop_reason=reason), "m")


def test_only_page_text_is_sent():
    c = FakeClient({})
    extract(HTML, c, "m")
    msgs = c.calls[0]["messages"]
    assert len(msgs) == 1 and msgs[0]["role"] == "user"
    assert msgs[0]["content"] == html_to_text(HTML)
    assert set(c.calls[0]) == {"model", "max_tokens", "system", "output_config", "messages"}


def test_new_keys_and_no_calculation_rule():
    from spotjobs.extract import SYSTEM_PROMPT

    for k in ("requires_specialist", "patients_per_hour", "city"):
        assert k in KEYS
    assert SCHEMA["properties"]["requires_specialist"]["type"] == ["boolean", "null"]
    assert "計算" in SYSTEM_PROMPT and "時給" in SYSTEM_PROMPT
    r = extract(HTML, FakeClient({"requires_specialist": True, "patients_per_hour": 6, "city": "北区"}), "m")
    assert (r["requires_specialist"], r["patients_per_hour"], r["city"]) == (True, 6, "北区")


def test_extract_usage_accumulates():
    import json as _json
    from types import SimpleNamespace as NS
    from spotjobs import extract as ex

    class C:
        class messages:
            @staticmethod
            def create(**kw):
                return NS(stop_reason="end_turn", content=[NS(type="text", text=_json.dumps({}))],
                          usage=NS(input_tokens=10, output_tokens=3))

    u = {}
    ex.extract("<p>x</p>", C, "m", usage=u)
    ex.extract("<p>x</p>", C, "m", usage=u)
    assert u == {"input_tokens": 20, "output_tokens": 6}


def test_schema_union_params_within_api_limit():
    # API は union 型（type 配列・anyOf・null を含む enum）の項目を 16 個までしか受け付けない
    n = sum(1 for v in SCHEMA["properties"].values()
            if isinstance(v.get("type"), list) or "anyOf" in v or None in v.get("enum", []))
    assert n <= 16


def test_normalize_empty_string_becomes_none():
    out = normalize({"date": "", "city": "北区", "evidence": ""})
    assert out["date"] is None and out["evidence"] is None and out["city"] == "北区"
