"""Lambda started by CloudWatch Logs whenever the demo app logs an ERROR."""
import base64
import gzip
import json
import os
import urllib.request

import boto3

from diagnose import diagnose

LOOKBACK_MS = 60_000
_logs = None


def _logs_client():
    global _logs
    if _logs is None:
        _logs = boto3.client("logs")
    return _logs


def decode_event(event):
    """CloudWatch sends log batches gzipped and base64-encoded."""
    return json.loads(gzip.decompress(base64.b64decode(event["awslogs"]["data"])))


def to_line(message):
    """Show the model 'LEVEL message' instead of raw JSON."""
    try:
        record = json.loads(message)
        return f'{record["level"]} {record["message"]}'
    except (ValueError, KeyError, TypeError):
        return message.strip()


def fetch_context(log_group, request_id, timestamp):
    """Get every log line from the failed request, not only the ERROR line."""
    pages = _logs_client().get_paginator("filter_log_events").paginate(
        logGroupName=log_group,
        startTime=timestamp - LOOKBACK_MS,
        endTime=timestamp + LOOKBACK_MS,
        filterPattern=f'{{ $.request_id = "{request_id}" }}',
    )
    return [to_line(e["message"]) for page in pages for e in page["events"]]


def slack_escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def slack_text(service, request_id, result):
    d = {k: slack_escape(v) if isinstance(v, str) else v for k, v in result.items()}
    note = "" if d["evidence_verified"] else " (not found in logs, check manually)"
    return (
        f":rotating_light: *Incident in {slack_escape(service)}*\n"
        f"*Likely cause:* {d['category']} ({d['confidence']} confidence)\n{d['cause']}\n"
        f"*Evidence:* `{d['evidence']}`{note}\n"
        f"*Suggested fix:* {d['suggested_fix']}\n"
        f"_Request {slack_escape(request_id)}. AI suggestion: a human should review it before acting._"
    )


def post_to_slack(text):
    request = urllib.request.Request(
        os.environ["SLACK_WEBHOOK_URL"],
        data=json.dumps({"text": text}).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10):
        pass


def handler(event, context):
    payload = decode_event(event)
    if payload.get("messageType") != "DATA_MESSAGE":
        return {"incidents": 0}  # CloudWatch also sends control messages

    # Several ERROR lines from one request count as one incident
    incidents = {}
    for log_event in payload["logEvents"]:
        record = json.loads(log_event["message"])
        incidents.setdefault(record["request_id"], (record, log_event))

    for request_id, (record, log_event) in incidents.items():
        lines = fetch_context(payload["logGroup"], request_id, log_event["timestamp"])
        error_line = to_line(log_event["message"])
        if error_line not in lines:  # search can lag a few seconds behind
            lines.append(error_line)
        result = diagnose(lines)
        print(json.dumps({"request_id": request_id, "lines": len(lines), **result}))
        post_to_slack(slack_text(record["service"], request_id, result))

    return {"incidents": len(incidents)}
