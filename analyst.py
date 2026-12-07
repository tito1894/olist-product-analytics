"""Phase 8: plain-English question -> SQL on olist.duckdb, written by a local model.

Usage: .venv\\Scripts\\python analyst.py "How many orders were late?" [--model ollama:<name>]

The model's SQL is untrusted. It runs only if it passes every guardrail:
  - the database is opened read-only, with file and network access switched off;
  - exactly one statement, which must be a SELECT or a WITH ... SELECT;
  - only the tables in ALLOWED_TABLES, and no table functions;
  - at most MAX_ROWS rows come back, and the query is stopped after TIMEOUT_SECONDS.
"""
import argparse
import json
import os
import re
import threading
import urllib.request

import duckdb

DB_PATH = "olist.duckdb"
# "provider:model". Add a provider to PROVIDERS to swap in another model, such as Claude.
DEFAULT_MODEL = os.environ.get("ANALYST_MODEL", "ollama:qwen2.5-coder:7b")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MAX_ROWS = 200
TIMEOUT_SECONDS = 30
ALLOWED_TABLES = (
    "customers", "geolocation", "order_items", "order_payments", "order_reviews",
    "orders", "products", "sellers", "product_category_name_translation",
)

NOTES = """Definitions used by this team:
- A delivered order has order_status = 'delivered' and a non-null order_delivered_customer_date.
- Late: order_delivered_customer_date::DATE > order_estimated_delivery_date::DATE. Arriving on the
  promised day is on time.
- An order can have several reviews. Use one per order: the latest by review_answer_timestamp.
- Bad review: review_score of 1 or 2.
- Good order: delivered, on time and rated 4 or 5. Good order rate = good orders as a share of
  delivered orders that have a review.
- A customer (a person) is customers.customer_unique_id. customer_id is different for every order.
- Repeat within 180 days: the customer orders again on a later calendar day, within 180 days of the
  day of their first order. Repeat rate = share of customers who do, counting only customers whose
  first order is on or after 2017-01-01 and at least 180 days before 2018-08-31.
- Revenue = sum of order_items.price (freight_value is not included).
- English category names are in product_category_name_translation."""


class Rejected(Exception):
    """Not a single read-only query. Final: the model gets no retry."""


class QueryError(Exception):
    """The query cannot run as written. The model gets one retry."""


def connect(path=DB_PATH):
    con = duckdb.connect(str(path), read_only=True, config={
        "enable_external_access": False,
        "autoinstall_known_extensions": False,
        "autoload_known_extensions": False,
        "memory_limit": "2GB",
    })
    con.execute("SET lock_configuration = true")
    return con


def _check_tables(node, visible):
    """Walk the parsed query. Every table must be allowed or be a CTE that is in scope."""
    if isinstance(node, list):
        for child in node:
            _check_tables(child, visible)
        return
    if not isinstance(node, dict):
        return
    ctes = node.get("cte_map", {}).get("map", [])
    for cte in ctes:
        name = cte["key"].lower()
        recursive = "RECURSIVE" in json.dumps(cte["value"])
        _check_tables(cte["value"], visible | {name} if recursive else visible)
        visible = visible | {name}
    if node.get("type") == "TABLE_FUNCTION":
        raise QueryError("table functions are not allowed")
    if node.get("type") == "BASE_TABLE":
        name = node["table_name"].lower()
        schema = node.get("schema_name", "").lower()
        catalog = node.get("catalog_name", "").lower()
        if catalog or schema not in ("", "main") or (name not in ALLOWED_TABLES and name not in visible):
            raise QueryError(f"table not allowed or does not exist: {node['table_name']}. "
                             f"Allowed tables: {', '.join(ALLOWED_TABLES)}")
    for key, child in node.items():
        if key != "cte_map":
            _check_tables(child, visible)


def check_sql(con, sql):
    """Return the query text if it passes the guardrails, else raise."""
    try:
        statements = con.extract_statements(sql)
    except duckdb.Error as error:
        raise QueryError(str(error)) from None
    if len(statements) != 1:
        raise Rejected(f"expected one statement, got {len(statements)}")
    query = statements[0].query.strip().rstrip(";").strip()
    # SHOW, DESCRIBE and PRAGMA are also parsed as SELECT, so check the first word as well.
    first = re.sub(r"^(\s|\(|--[^\n]*\n|/\*.*?\*/)+", "", query, flags=re.S)
    if statements[0].type != duckdb.StatementType.SELECT or not re.match(r"(?i)(select|with)\b", first):
        raise Rejected("only SELECT or WITH queries are allowed")
    tree = json.loads(con.execute("SELECT json_serialize_sql(?::VARCHAR)", [query]).fetchone()[0])
    if tree.get("error"):
        raise Rejected(f"query could not be inspected: {tree.get('error_message')}")
    _check_tables(tree["statements"], frozenset())
    return query


def run_sql(con, sql):
    """Check and run a query. Returns (columns, rows, truncated)."""
    query = check_sql(con, sql)
    timer = threading.Timer(TIMEOUT_SECONDS, con.interrupt)
    timer.start()
    try:
        cursor = con.execute(f"SELECT * FROM (\n{query}\n) AS limited LIMIT {MAX_ROWS + 1}")
        rows = cursor.fetchall()
        columns = [c[0] for c in cursor.description]
    except duckdb.Error as error:
        raise QueryError(str(error)) from None
    finally:
        timer.cancel()
    return columns, rows[:MAX_ROWS], len(rows) > MAX_ROWS


def system_prompt(con):
    schema = []
    for table in ALLOWED_TABLES:
        columns = con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = ? ORDER BY ordinal_position", [table]).fetchall()
        if columns:
            schema.append(f"{table}({', '.join(f'{name} {kind}' for name, kind in columns)})")
    return ("You write DuckDB SQL that answers business questions about a Brazilian marketplace.\n"
            "Reply with one SELECT query (WITH is fine) in a ```sql block and nothing else.\n"
            "Return only the columns the question asks for, in the order asked. "
            "Percentages are on a 0-100 scale.\n\n"
            "Tables:\n" + "\n".join(schema) + "\n\n" + NOTES)


def extract_sql(reply):
    block = re.search(r"```(?:sql)?\s*(.*?)```", reply, flags=re.S | re.I)
    return (block.group(1) if block else reply).strip()


class OllamaModel:
    def __init__(self, name):
        self.name = name

    def generate(self, messages):
        body = json.dumps({
            "model": self.name,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192},
        }).encode()
        request = urllib.request.Request(
            f"{OLLAMA_URL}/api/chat", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.load(response)["message"]["content"]


PROVIDERS = {"ollama": OllamaModel}


def get_model(spec=DEFAULT_MODEL):
    provider, _, name = spec.partition(":")
    if provider not in PROVIDERS or not name:
        raise ValueError(f"unknown model '{spec}'. Use provider:model with provider in {list(PROVIDERS)}")
    return PROVIDERS[provider](name)


def ask(question, model, con):
    """Ask the model for SQL and run it, with one retry. Always returns a dict with 'ok'."""
    messages = [{"role": "system", "content": system_prompt(con)},
                {"role": "user", "content": question}]
    attempts = []
    for _ in range(2):
        reply = model.generate(messages)
        sql = extract_sql(reply)
        try:
            columns, rows, truncated = run_sql(con, sql)
        except Rejected as error:
            attempts.append({"sql": sql, "error": str(error)})
            return {"ok": False, "attempts": attempts,
                    "message": f"Refused: {error}. Nothing was run."}
        except QueryError as error:
            attempts.append({"sql": sql, "error": str(error)})
            messages += [{"role": "assistant", "content": reply},
                         {"role": "user", "content": f"That query failed: {error}\nReturn a corrected query."}]
        else:
            attempts.append({"sql": sql, "error": None})
            return {"ok": True, "attempts": attempts, "sql": sql,
                    "columns": columns, "rows": rows, "truncated": truncated}
    return {"ok": False, "attempts": attempts,
            "message": f"Could not answer: the SQL failed twice. Last error: {attempts[-1]['error']}"}


def main():
    parser = argparse.ArgumentParser(description="Ask a question about the Olist data.")
    parser.add_argument("question")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    try:
        result = ask(args.question, get_model(args.model), connect())
    except OSError as error:
        raise SystemExit(f"Could not reach the model at {OLLAMA_URL}: {error}")
    if not result["ok"]:
        raise SystemExit(result["message"])
    print(result["sql"])
    print()
    print(*result["columns"], sep=" | ")
    for row in result["rows"]:
        print(*row, sep=" | ")
    if result["truncated"]:
        print(f"(first {MAX_ROWS} rows only)")
    print()
    print("Written by an AI model: check the SQL before relying on the answer.")


if __name__ == "__main__":
    main()
