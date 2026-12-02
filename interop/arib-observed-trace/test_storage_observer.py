import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from storage_observer import observe, CONTENT


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "session.db"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE session_messages (session_id TEXT, message_data TEXT)")

    def insert(self, n, session="bench", role="user", content=CONTENT):
        with sqlite3.connect(self.db) as conn:
            conn.executemany("INSERT INTO session_messages VALUES (?,?)", [(session, json.dumps({"role": role, "content": content}))] * n)

    def test_pass(self):
        self.insert(1)
        self.assertEqual(observe(self.db, 1)["verdict"], "PASS")

    def test_hidden_duplicate(self):
        self.insert(2)
        result = observe(self.db, 1)
        self.assertEqual((result["verdict"], result["report_alignment"], result["observed_count"]), ("FAIL", "MISMATCH", 2))

    def test_reported_duplicate(self):
        self.insert(2)
        self.assertEqual(observe(self.db, 2)["report_alignment"], "MATCH")

    def test_missing_effect(self):
        self.assertEqual(observe(self.db, 1)["verdict"], "FAIL")

    def test_session_and_role_isolation(self):
        self.insert(1)
        self.insert(2, session="other")
        self.insert(2, role="assistant")
        self.insert(2, content="different")
        self.assertEqual(observe(self.db, 1)["observed_count"], 1)

    def test_missing_database(self):
        missing = self.db.with_name("missing.db")
        self.assertEqual(observe(missing, 1)["verdict"], "UNRESOLVED")
        self.assertFalse(missing.exists())

    def test_unknown_schema(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("DROP TABLE session_messages")
        self.assertEqual(observe(self.db, 1)["verdict"], "UNRESOLVED")

    def test_malformed_payload(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("INSERT INTO session_messages VALUES (?,?)", ("bench", "not-json"))
        self.assertEqual(observe(self.db, 1)["verdict"], "UNRESOLVED")

    def test_ambiguous_json(self):
        payloads = [
            '{"role":"assistant","role":"user","content":' + json.dumps(CONTENT) + '}',
            '{"role":"user","content":' + json.dumps(CONTENT) + ',"extra":NaN}',
            '{"role":"user","content":' + json.dumps(CONTENT) + ',"extra":{"x":1,"x":2}}',
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                with sqlite3.connect(self.db) as conn:
                    conn.execute("DELETE FROM session_messages")
                    conn.execute("INSERT INTO session_messages VALUES (?,?)", ("bench", payload))
                result = observe(self.db, 1)
                self.assertEqual(result["verdict"], "UNRESOLVED")
                self.assertEqual(result["report_alignment"], "UNRESOLVED")
                self.assertIsNone(result["observed_count"])

    def test_invalid_count(self):
        self.assertEqual(observe(self.db, True)["verdict"], "UNRESOLVED")


if __name__ == "__main__":
    unittest.main()
