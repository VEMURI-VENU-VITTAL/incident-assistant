"""Demo orders API. Call /orders?fail=<name> to simulate a production failure.

The failures are simulated: the app writes the logs a real failure would leave.
The logs never name the failure type, so the AI has to work it out.
"""
import json
import uuid

FAILURES = {
    "db_timeout": [
        ("INFO", "db pool stats: active=20 idle=0 waiting=37 max=20"),
        ("ERROR", "OperationalError: could not obtain connection from pool within 5000ms"),
    ],
    "bad_deploy": [
        ("INFO", "app started version=2.4.1 previous=2.4.0 age=94s"),
        ("ERROR", "KeyError: 'discount_code' at pricing.py:42 in apply_discount"),
    ],
    "memory_leak": [
        ("INFO", "process stats: rss=498MB limit=512MB rss_1h_ago=210MB requests_per_min=steady"),
        ("ERROR", "MemoryError: unable to allocate 16MB while building response"),
    ],
    "dependency_down": [
        ("INFO", "calling https://payments.example.com/charge attempt=3 of 3"),
        ("ERROR", "upstream payments.example.com returned HTTP 503 after 3 attempts"),
    ],
    "expired_credentials": [
        ("INFO", "loading inventory from partner API, token issued 91 days ago"),
        ("ERROR", "partner API returned HTTP 401: token is no longer valid"),
    ],
}


def log(level, message, request_id):
    # One JSON object per line lets CloudWatch filter on $.level and $.request_id
    print(json.dumps({
        "level": level,
        "service": "orders-api",
        "request_id": request_id,
        "message": message,
    }))


def respond(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }


def handler(event, context):
    request_id = str(uuid.uuid4())
    fail = (event.get("queryStringParameters") or {}).get("fail")
    log("INFO", "GET /orders received", request_id)

    if not fail:
        return respond(200, {"orders": [{"id": 1, "item": "keyboard"}]})
    if fail not in FAILURES:
        return respond(400, {"error": "unknown failure", "choose_from": list(FAILURES)})

    for level, message in FAILURES[fail]:
        log(level, message, request_id)
    return respond(500, {"error": "internal server error", "request_id": request_id})
