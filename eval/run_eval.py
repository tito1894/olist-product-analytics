"""Run the 30-question accuracy test. Grading compares result sets, never SQL text.

Usage: .venv\\Scripts\\python eval\\run_eval.py [--model ollama:<name>]
       .venv\\Scripts\\python eval\\run_eval.py --gold      (print the gold answers only)
"""
import argparse
import datetime
import decimal
import json
import math
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import analyst  # noqa: E402

# Floating-point answers may differ by this much (covers rounding to one decimal place).
TOLERANCE = 0.05


def _plain(value):
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, datetime.datetime) and value.time() == datetime.time():
        value = value.date()
    if isinstance(value, datetime.date):
        return value.isoformat()
    return value


def _same_value(a, b):
    a, b = _plain(a), _plain(b)
    if isinstance(a, float) or isinstance(b, float):
        if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
            return False
        return math.isclose(a, b, rel_tol=0, abs_tol=TOLERANCE)
    return a == b


def _same_row(a, b):
    return len(a) == len(b) and all(map(_same_value, a, b))


def same_result(gold, answer, ordered):
    """Same rows with the same columns in the same order. Column names are ignored."""
    if len(gold) != len(answer):
        return False
    if ordered:
        return all(map(_same_row, gold, answer))
    unused = list(answer)
    for row in gold:
        for i, candidate in enumerate(unused):
            if _same_row(row, candidate):
                del unused[i]
                break
        else:
            return False
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=analyst.DEFAULT_MODEL)
    parser.add_argument("--gold", action="store_true")
    args = parser.parse_args()

    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    con = analyst.connect(ROOT / analyst.DB_PATH)
    gold = {}
    for q in questions:
        _, rows, truncated = analyst.run_sql(con, q["sql"])
        assert rows and not truncated, f"gold query {q['id']} is empty or over the row limit"
        gold[q["id"]] = rows

    if args.gold:
        for q in questions:
            print(q["id"], q["level"], q["question"])
            print("   ", gold[q["id"]][:8])
        return

    model = analyst.get_model(args.model)
    results = []
    for q in questions:
        started = time.time()
        answer = analyst.ask(q["question"], model, con)
        if not answer["ok"]:
            outcome = "no answer"
        elif not answer["truncated"] and same_result(gold[q["id"]], answer["rows"], q["ordered"]):
            outcome = "correct"
        else:
            outcome = "wrong result"
        results.append({
            "id": q["id"], "level": q["level"], "question": q["question"], "outcome": outcome,
            "attempts": answer["attempts"], "seconds": round(time.time() - started, 1),
            "gold_rows": [[_plain(v) for v in row] for row in gold[q["id"]][:10]],
            "answer_rows": [[_plain(v) for v in row] for row in answer.get("rows", [])[:10]],
        })
        print(f"{q['id']:>2} {q['level']:6} {outcome:12} {results[-1]['seconds']:>6}s", flush=True)

    score = {level: [sum(r["outcome"] == "correct" for r in results if r["level"] == level),
                     sum(r["level"] == level for r in results)]
             for level in ("easy", "medium", "hard")}
    correct = sum(r["outcome"] == "correct" for r in results)
    report = {
        "model": args.model, "date": datetime.date.today().isoformat(),
        "correct": correct, "total": len(results), "by_level": score,
        "no_answer": sum(r["outcome"] == "no answer" for r in results),
        "wrong_result": sum(r["outcome"] == "wrong result" for r in results),
        "needed_retry": sum(len(r["attempts"]) > 1 for r in results),
        "results": results,
    }
    out = HERE / "results" / (re.sub(r"[^A-Za-z0-9.-]+", "_", args.model) + ".json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print()
    print(f"score {correct}/{len(results)}", score, f"saved to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
