import json
import subprocess
from types import SimpleNamespace

import pytest

from spotjobs import cli, extract

OK = {"status": "SUCCESS", "response": "", "structured_output": {"date": "2026-12-20", "facility_name": "A病院"},
      "usage": {"input_tokens": 100, "output_tokens": 20, "thinking_tokens": 5}}


def fake_run(out, calls=None, rc=0):
    def run(cmd, **kw):
        if calls is not None:
            calls.append((cmd, kw))
        if isinstance(out, Exception):
            raise out
        return SimpleNamespace(stdout=out if isinstance(out, str) else json.dumps(out), returncode=rc)
    return run


def test_extract_success_and_usage():
    calls, usage = [], {}
    c = extract.AgyClient(run=fake_run(OK, calls))
    r = extract.extract("本文", c, "ignored", is_html=False, usage=usage)
    assert r["date"] == "2026-12-20" and r["facility_name"] == "A病院"
    assert usage == {"input_tokens": 100, "output_tokens": 20}
    cmd, kw = calls[0]
    assert "--model" not in cmd
    assert kw["capture_output"] and kw["text"] and kw["timeout"] == 210


def test_command_flags_and_model():
    calls = []
    extract.extract("x", extract.AgyClient(model="m1", run=fake_run(OK, calls)), "ignored", is_html=False)
    cmd = calls[0][0]
    for f in ("--json-schema", "--sandbox", "--disable-slash-commands"):
        assert f in cmd
    assert cmd[cmd.index("--mode") + 1] == "plan"
    assert "--dangerously-skip-permissions" not in cmd
    assert cmd[cmd.index("--model") + 1] == "m1"


def test_env_dropped(monkeypatch):
    monkeypatch.setenv("SECRET_X", "v")
    monkeypatch.setenv("KEEP_Y", "v")
    calls = []
    extract.extract("x", extract.AgyClient(drop_env=["SECRET_X"], run=fake_run(OK, calls)), "m", is_html=False)
    env = calls[0][1]["env"]
    assert "SECRET_X" not in env and env["KEEP_Y"] == "v"


def test_auth_error():
    err = {"status": "ERROR", "response": "", "error": "authentication failed or timed out"}
    with pytest.raises(extract.AgyAuthError):
        extract.extract("x", extract.AgyClient(run=fake_run(err, rc=1)), "m", is_html=False)


@pytest.mark.parametrize("out", [
    {"status": "ERROR", "error": "boom"},
    "not json",
    subprocess.TimeoutExpired("agy", 210),
])
def test_other_errors(out):
    with pytest.raises(ValueError):
        extract.extract("x", extract.AgyClient(run=fake_run(out)), "m", is_html=False)


def test_make_client_switch(monkeypatch):
    sites = [{"login": {"credential_env": {"id": "A_ID", "password": "A_PW"}}}]
    app = {"llm_backend": "agy", "agy_model": None, "agy_effort": "low", "agy_timeout_sec": 99}
    c = cli._make_client(app, sites)
    assert isinstance(c, extract.AgyClient)
    assert set(c.drop_env) == {"A_ID", "A_PW", "ANTHROPIC_API_KEY"} and c.timeout_sec == 99
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(cli.MissingApiKey):
        cli._make_client({"llm_backend": "anthropic"}, sites)
    with pytest.raises(ValueError):
        cli._make_client({"llm_backend": "x"}, sites)
