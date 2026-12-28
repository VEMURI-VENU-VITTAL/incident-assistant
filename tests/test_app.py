"""Offline tests: no AWS account needed. Run with: python -m pytest"""
import base64
import gzip
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "diagnoser"), str(ROOT / "demo_app")]

import app  # noqa: E402
import diagnose as dx  # noqa: E402
import handler as h  # noqa: E402

GOOD = {"category": "db_timeout", "confidence": "high", "cause": "Pool is full",
        "evidence": "pool full", "suggested_fix": "Check queries"}


class FakeBedrock:
    def __init__(self, text):
        self.text = text

    def converse(self, **kwargs):
        self.kwargs = kwargs
        return {"output": {"message": {"content": [{"text": self.text}]}}}


def test_every_failure_has_a_runbook():
    assert set(app.FAILURES) == set(dx.RUNBOOKS)


@pytest.mark.parametrize("name", app.FAILURES)
def test_demo_app_failure_logs_one_error(name, capsys):
    reply = app.handler({"queryStringParameters": {"fail": name}}, None)
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert reply["statusCode"] == 500
    assert [r["level"] for r in records].count("ERROR") == 1
    assert name not in json.dumps(records)  # logs must not give the answer away


def test_demo_app_ok_and_unknown():
    assert app.handler({}, None)["statusCode"] == 200
    assert app.handler({"queryStringParameters": {"fail": "x"}}, None)["statusCode"] == 400


def test_diagnose_reads_fenced_json():
    client = FakeBedrock("```json\n" + json.dumps(GOOD) + "\n```")
    result = dx.diagnose(["ERROR pool full"], client)
    assert result["category"] == "db_timeout"
    assert result["evidence_verified"] is True


def test_gemini_provider(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append(request)
        reply = {"candidates": [{"content": {"parts": [{"text": json.dumps(GOOD)}]}}]}
        return io.BytesIO(json.dumps(reply).encode())

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(dx.urllib.request, "urlopen", fake_urlopen)
    assert dx.diagnose(["ERROR pool full"])["category"] == "db_timeout"
    assert "test-key" not in seen[0].full_url  # keys in URLs end up in logs


def test_timeout_is_retried(monkeypatch):
    replies = [TimeoutError("slow"), io.BytesIO(b'{"ok": true}')]

    def fake_urlopen(request, timeout):
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(dx.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(dx.time, "sleep", lambda s: None)
    assert dx.post_json("request") == {"ok": True}


def test_bad_key_is_not_retried(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(1)
        raise dx.urllib.error.HTTPError("u", 403, "no", {}, io.BytesIO(b"bad key"))

    monkeypatch.setattr(dx.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(RuntimeError, match="bad key"):
        dx.post_json("request")
    assert len(calls) == 1


def test_unknown_provider_fails(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "typo")
    with pytest.raises(RuntimeError):
        dx.diagnose(["ERROR x"])


def test_invented_evidence_lowers_confidence():
    result = dx.parse_reply(json.dumps(GOOD), ["ERROR something else"])
    assert result["evidence_verified"] is False
    assert result["confidence"] == "low"


def test_unlisted_category_becomes_unknown():
    result = dx.parse_reply(json.dumps({**GOOD, "category": "aliens"}), ["pool full"])
    assert result["category"] == "unknown"


def test_reply_without_json_fails():
    with pytest.raises(ValueError):
        dx.parse_reply("sorry", [])


def make_event(messages, kind="DATA_MESSAGE"):
    payload = {"messageType": kind, "logGroup": "g",
               "logEvents": [{"timestamp": 100_000, "message": m} for m in messages]}
    return {"awslogs": {"data": base64.b64encode(gzip.compress(json.dumps(payload).encode()))}}


def test_handler_sends_one_message_per_request(monkeypatch):
    sent = []
    monkeypatch.setattr(h, "fetch_context", lambda *a: ["INFO pool stats"])
    monkeypatch.setattr(h, "diagnose", lambda lines: dx.parse_reply(json.dumps(GOOD), lines))
    monkeypatch.setattr(h, "post_to_slack", sent.append)
    error = json.dumps({"level": "ERROR", "service": "orders-api",
                        "request_id": "r1", "message": "pool full"})
    assert h.handler(make_event([error, error]), None) == {"incidents": 1}
    assert len(sent) == 1
    assert "db_timeout" in sent[0] and "`pool full`" in sent[0]


def test_handler_ignores_control_messages():
    assert h.handler(make_event([], "CONTROL_MESSAGE"), None) == {"incidents": 0}


def test_slack_text_is_escaped():
    result = dx.parse_reply(json.dumps({**GOOD, "cause": "<!channel> hi"}), ["pool full"])
    assert "<!channel>" not in h.slack_text("s", "r", result)
