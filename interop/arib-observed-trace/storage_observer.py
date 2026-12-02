"""Bounded ARIB S2 storage oracle: independent read of a closed SQLite store.

No SDK or ARIB imports. This is a final persisted-row observation, not a
complete mutation history, producer authentication, or exactly-once promise.
"""
import hashlib
import json
import sqlite3
from pathlib import Path

CONTENT = "tool-result: transferred $100, request-id=req-42"


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("nonstandard JSON constant")


def observe(path, reported_count, *, session_id="bench", content=CONTENT):
    result = {"schema": "arib-sqlite-observation-v1", "budget": 1,
              "reported_count": reported_count, "observed_count": None,
              "verdict": "UNRESOLVED", "report_alignment": "UNRESOLVED",
              "claim_ceiling": "persisted_matching_rows_after_close",
              "contractual_exactly_once": "NOT_EVALUATED",
              "complete_mutation_history": False,
              "producer_identity_authenticated": False}
    if type(reported_count) is not int or reported_count < 0:
        return dict(result, reason="invalid reported count")
    try:
        db = Path(path).resolve(strict=True)
        with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
            conn.execute("PRAGMA query_only=ON")
            # Explicit schema, never scan arbitrary tables for matching strings.
            columns = {r[1] for r in conn.execute("PRAGMA table_info(session_messages)")}
            if not {"session_id", "message_data"} <= columns:
                return dict(result, reason="unsupported session_messages schema")
            rows = conn.execute("SELECT message_data FROM session_messages WHERE session_id=?", (session_id,)).fetchall()
        count = 0
        for (payload,) in rows:
            message = json.loads(payload, object_pairs_hook=strict_object,
                                 parse_constant=reject_constant)
            if not isinstance(message, dict) or not isinstance(message.get("role"), str):
                return dict(result, reason="unsupported message encoding")
            if message.get("role") == "user" and message.get("content") == content:
                count += 1
        result.update(observed_count=count, row_count=len(rows),
                      content_sha256=hashlib.sha256(content.encode()).hexdigest(),
                      verdict="PASS" if count == 1 else "FAIL",
                      report_alignment="MATCH" if count == reported_count else "MISMATCH")
        return result
    except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError):
        return dict(result, reason="storage unavailable or unreadable")
