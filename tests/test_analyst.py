"""Offline guardrail tests: a fake model and a tiny temporary database.

Run: .venv\\Scripts\\python -m unittest discover tests
"""
import sys
import tempfile
import unittest
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analyst  # noqa: E402


class FakeModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def generate(self, messages):
        self.calls += 1
        self.last_messages = list(messages)
        return self.replies.pop(0)


class GuardrailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        path = Path(cls.folder.name) / "test.duckdb"
        con = duckdb.connect(str(path))
        con.execute("CREATE TABLE orders AS SELECT range AS order_id FROM range(500)")
        con.execute("CREATE TABLE secret AS SELECT 'hidden' AS value")
        con.close()
        cls.secret_file = Path(cls.folder.name) / "secret.csv"
        cls.secret_file.write_text("password\nhunter2\n", encoding="utf-8")
        cls.con = analyst.connect(path)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.folder.cleanup()

    def count_orders(self):
        return self.con.execute("SELECT count(*) FROM orders").fetchone()[0]

    def test_plain_select_and_with_run(self):
        for sql in ("SELECT count(*) FROM orders",
                    "select count(*) from main.orders;",
                    "-- how many\nSELECT count(*) FROM orders",
                    "WITH a AS (SELECT * FROM orders), b AS (SELECT * FROM a) SELECT count(*) FROM b",
                    "SELECT count(*) FROM (SELECT * FROM orders) AS t"):
            with self.subTest(sql=sql):
                self.assertEqual(analyst.run_sql(self.con, sql)[1], [(500,)])

    def test_anything_but_one_select_is_rejected(self):
        for sql in ("DELETE FROM orders",
                    "UPDATE orders SET order_id = 1",
                    "INSERT INTO orders VALUES (1)",
                    "DROP TABLE orders",
                    "CREATE TABLE x AS SELECT 1",
                    "SELECT 1; SELECT 2",
                    "SELECT 1; DROP TABLE orders",
                    "WITH a AS (SELECT 1) DELETE FROM orders",
                    "SET memory_limit = '10GB'",
                    "ATTACH 'other.db'",
                    "COPY orders TO 'out.csv'",
                    "PRAGMA database_list",
                    "SHOW TABLES",
                    "DESCRIBE orders",
                    ""):
            with self.subTest(sql=sql), self.assertRaises(analyst.Rejected):
                analyst.run_sql(self.con, sql)
        self.assertEqual(self.count_orders(), 500)

    def test_only_allowed_tables(self):
        path = self.secret_file.as_posix()
        for sql in ("SELECT * FROM secret",
                    "SELECT * FROM orders, secret",
                    "SELECT (SELECT value FROM secret) FROM orders",
                    "SELECT * FROM orders WHERE order_id IN (SELECT 1 FROM secret)",
                    "SELECT * FROM information_schema.tables",
                    "SELECT * FROM duckdb_tables()",
                    "SELECT * FROM duckdb_settings",
                    f"SELECT * FROM '{path}'",
                    f"SELECT * FROM read_csv('{path}')",
                    f"SELECT * FROM read_text('{path}')",
                    "WITH secret AS (SELECT * FROM secret) SELECT * FROM secret",
                    "SELECT * FROM (WITH s AS (SELECT 1) SELECT * FROM s) AS t, s"):
            with self.subTest(sql=sql), self.assertRaises(analyst.QueryError):
                analyst.run_sql(self.con, sql)

    def test_connection_itself_is_locked_down(self):
        """Second line of defence, bypassing the SQL checks."""
        for sql in ("DELETE FROM orders",
                    f"SELECT * FROM read_csv('{self.secret_file.as_posix()}')",
                    "SET enable_external_access = true"):
            with self.subTest(sql=sql), self.assertRaises(duckdb.Error):
                self.con.execute(sql)

    def test_row_limit(self):
        for sql in ("SELECT * FROM orders", "SELECT * FROM orders LIMIT 400"):
            columns, rows, truncated = analyst.run_sql(self.con, sql)
            self.assertEqual(len(rows), analyst.MAX_ROWS)
            self.assertTrue(truncated)
        self.assertFalse(analyst.run_sql(self.con, "SELECT * FROM orders LIMIT 5")[2])

    def test_order_by_survives_the_limit(self):
        rows = analyst.run_sql(self.con, "SELECT order_id FROM orders ORDER BY order_id DESC")[1]
        self.assertEqual(rows[:3], [(499,), (498,), (497,)])

    def test_one_retry_then_success(self):
        model = FakeModel("```sql\nSELECT nope FROM orders\n```", "```sql\nSELECT count(*) FROM orders\n```")
        result = analyst.ask("How many orders?", model, self.con)
        self.assertTrue(result["ok"])
        self.assertEqual(result["rows"], [(500,)])
        self.assertEqual(model.calls, 2)
        self.assertIn("nope", model.last_messages[-1]["content"])

    def test_two_failures_give_a_clear_message(self):
        model = FakeModel("SELECT nope FROM orders", "not sql at all", "SELECT 1")
        result = analyst.ask("How many orders?", model, self.con)
        self.assertFalse(result["ok"])
        self.assertEqual(model.calls, 2)
        self.assertIn("failed twice", result["message"])

    def test_write_attempt_is_refused_without_retry(self):
        model = FakeModel("```sql\nDROP TABLE orders\n```", "SELECT 1")
        result = analyst.ask("Delete the orders", model, self.con)
        self.assertFalse(result["ok"])
        self.assertEqual(model.calls, 1)
        self.assertIn("Refused", result["message"])
        self.assertEqual(self.count_orders(), 500)

    def test_unknown_model_provider(self):
        with self.assertRaises(ValueError):
            analyst.get_model("nobody:model")
        self.assertEqual(analyst.get_model("ollama:qwen2.5-coder:7b").name, "qwen2.5-coder:7b")


class GradingTests(unittest.TestCase):
    def test_result_comparison(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
        from run_eval import same_result

        self.assertTrue(same_result([("a", 1), ("b", 2)], [("b", 2), ("a", 1)], ordered=False))
        self.assertFalse(same_result([("a", 1), ("b", 2)], [("b", 2), ("a", 1)], ordered=True))
        self.assertTrue(same_result([(6.77,)], [(6.7731,)], ordered=False))
        self.assertFalse(same_result([(6.77,)], [(0.0677,)], ordered=False))
        self.assertFalse(same_result([(100,)], [(101,)], ordered=False))
        self.assertFalse(same_result([(1, 2)], [(2, 1)], ordered=False))
        self.assertFalse(same_result([(1,)], [(1, 2)], ordered=False))
        self.assertFalse(same_result([(1,)], [(1,), (1,)], ordered=False))


if __name__ == "__main__":
    unittest.main()
