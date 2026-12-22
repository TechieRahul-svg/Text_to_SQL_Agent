import contextlib
import io
import json
import math
import re
import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

import sqlglot

from check_dataset import DEFAULT_DATASET_PATH, load_dataset, validate_dataset
from src.agent import ask_question
from src.database import get_query_connection

RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
DIFFICULTIES = ("easy", "medium", "hard")
FLOAT_REL_TOL = 1e-6
FLOAT_ABS_TOL = 1e-6


def execute_gold_sql(gold_sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute reference SQL against the read-only, authorizer-protected database."""
    connection = get_query_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(gold_sql)
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
        return columns, rows
    finally:
        connection.close()


def is_ordered_query(sql: str) -> bool:
    """Return True when the top-level SQL query contains an ORDER BY clause."""
    try:
        parsed = sqlglot.parse_one(sql, read="sqlite")
        return parsed.args.get("order") is not None
    except sqlglot.errors.ParseError:
        return bool(re.search(r"\bORDER\s+BY\b", sql, flags=re.IGNORECASE))


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def values_equal(
    actual: Any,
    expected: Any,
    rel_tol: float = FLOAT_REL_TOL,
    abs_tol: float = FLOAT_ABS_TOL,
) -> bool:
    """Compare two SQL cell values, handling NULLs and floating-point tolerance."""
    if actual is None or expected is None:
        return actual is None and expected is None

    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected

    if _is_number(actual) and _is_number(expected):
        return math.isclose(
            float(actual),
            float(expected),
            rel_tol=rel_tol,
            abs_tol=abs_tol,
        )

    return actual == expected


def _normalize_row(row: dict[str, Any] | tuple[Any, ...] | list[Any]) -> tuple[Any, ...]:
    """Convert a result row to a tuple of values, ignoring column aliases."""
    if isinstance(row, dict):
        return tuple(row.values())
    return tuple(row)


def rows_equal(actual_row: tuple[Any, ...], expected_row: tuple[Any, ...]) -> bool:
    if len(actual_row) != len(expected_row):
        return False
    return all(
        values_equal(actual_val, expected_val)
        for actual_val, expected_val in zip(actual_row, expected_row)
    )


def compare_results(
    actual_rows: list[dict[str, Any] | tuple[Any, ...] | list[Any]],
    expected_rows: list[dict[str, Any] | tuple[Any, ...] | list[Any]],
    ordered: bool = False,
) -> bool:
    """
    Compare actual and expected query results independent of column aliases.

    Normalization and limitations:
    - Column aliases are ignored; values are compared positionally within each row.
    - SQLite NULL values match only NULL.
    - Numeric values use math.isclose(..., rel_tol=1e-6, abs_tol=1e-6).
    - When ordered=True, row order must match exactly.
    - When ordered=False, rows are matched as a multiset (order-independent,
      preserving duplicates) using greedy tolerance-aware matching.
    - Limitation: If a query returns the same columns in a different positional
      order, this comparator treats the rows as unequal.
    """
    if len(actual_rows) != len(expected_rows):
        return False

    norm_actual = [_normalize_row(row) for row in actual_rows]
    norm_expected = [_normalize_row(row) for row in expected_rows]

    if ordered:
        return all(
            rows_equal(a_row, e_row)
            for a_row, e_row in zip(norm_actual, norm_expected)
        )

    remaining_expected = list(norm_expected)
    for a_row in norm_actual:
        match_index = None
        for idx, e_row in enumerate(remaining_expected):
            if rows_equal(a_row, e_row):
                match_index = idx
                break
        if match_index is None:
            return False
        remaining_expected.pop(match_index)

    return True


def _number_appears_in_text(value: int | float | Decimal, text: str) -> bool:
    """Check whether a numeric value appears in text (allowing commas / rounding)."""
    num = float(value)
    # Remove commas inside formatted numbers (e.g., "3,503" -> "3503").
    normalized_text = re.sub(r"(?<=\d),(?=\d)", "", text)
    candidates = re.findall(r"-?\d+(?:\.\d+)?", normalized_text)
    for candidate in candidates:
        cand_num = float(candidate)
        if math.isclose(cand_num, num, rel_tol=1e-4, abs_tol=0.01):
            return True
    return False


def check_answer_correctness(
    answer: str | None,
    expected_rows: list[tuple[Any, ...]],
) -> bool | str:
    """
    Deterministically check whether key values appear in the answer text.

    Only evaluates single-row results (scalar or small single-row records)
    to avoid brittle wording checks. Returns 'not_evaluated' otherwise.
    """
    if not answer or not answer.strip():
        return "not_evaluated"

    if len(expected_rows) != 1:
        return "not_evaluated"

    row = _normalize_row(expected_rows[0])
    if len(row) == 0 or len(row) > 4:
        return "not_evaluated"

    # Collapse all Unicode whitespace (e.g. narrow no-break space U+202F) to regular spaces.
    normalized_answer = re.sub(r"\s+", " ", answer).lower()
    for value in row:
        if value is None:
            return "not_evaluated"
        if _is_number(value):
            if not _number_appears_in_text(value, answer):
                return False
        elif isinstance(value, str):
            normalized_value = re.sub(r"\s+", " ", value).lower()
            if normalized_value not in normalized_answer:
                return False
        else:
            return "not_evaluated"

    return True


def _extract_generated_sql_from_log(log_text: str) -> str | None:
    """Extract SQL printed by src.agent.ask_question() if execution aborted later."""
    match = re.search(
        r"Generated SQL:\s*\n(.*?)(?:\n\s*\[2/4\] Validating SQL\.\.\.)",
        log_text,
        flags=re.DOTALL,
    )
    if match:
        sql = match.group(1).strip()
        return sql or None
    return None


def _classify_failure_stage(log_text: str, error: Exception) -> str:
    """Determine which agent pipeline stage failed."""
    if "[4/4] Generating answer..." in log_text:
        return "answer_generation"
    if "[3/4] Executing SQL..." in log_text:
        return "sql_execution"
    if "[2/4] Validating SQL..." in log_text:
        return "sql_validation"
    if "[1/4] Generating SQL..." in log_text:
        return "sql_generation"

    message = str(error).lower()
    validation_markers = (
        "unsafe sql",
        "only one sql statement",
        "only select-based",
        "invalid sql syntax",
        "sql query cannot be empty",
        "validation",
    )
    if any(marker in message for marker in validation_markers):
        return "sql_validation"
    if any(marker in message for marker in ("database execution", "database error", "timeout", "exceeded the 3-second")):
        return "sql_execution"
    if "answer" in message:
        return "answer_generation"
    return "sql_generation"


def evaluate_case(
    case: dict[str, Any],
    agent_fn: Callable[[str], dict[str, Any]] = ask_question,
    gold_executor: Callable[[str], tuple[list[str], list[tuple[Any, ...]]]] = execute_gold_sql,
) -> dict[str, Any]:
    """Run one benchmark test case end-to-end with isolated stage error handling."""
    record: dict[str, Any] = {
        "id": case["id"],
        "difficulty": case["difficulty"].strip().lower(),
        "question": case["question"],
        "gold_sql": case["gold_sql"],
        "generated_sql": None,
        "sql_generation_success": False,
        "sql_validation_success": False,
        "sql_execution_success": False,
        "result_correct": False,
        "answer_generation_success": False,
        "answer_correct": "not_evaluated",
        "latency_seconds": 0.0,
        "error": None,
    }

    # Step 1: Execute reference SQL.
    expected_rows: list[tuple[Any, ...]] | None = None
    gold_error: str | None = None
    try:
        _, expected_rows = gold_executor(case["gold_sql"])
    except Exception as error:
        gold_error = f"Gold SQL execution failed: {error}"

    # Step 2: Run the agent and measure total latency.
    log_buffer = io.StringIO()
    agent_response: dict[str, Any] | None = None
    start_time = time.perf_counter()
    try:
        with contextlib.redirect_stdout(log_buffer):
            agent_response = agent_fn(case["question"])
        record["latency_seconds"] = round(time.perf_counter() - start_time, 4)
        record["generated_sql"] = agent_response.get("sql")
        record["sql_generation_success"] = True
        record["sql_validation_success"] = True
        record["sql_execution_success"] = True
        answer = agent_response.get("answer")
        record["answer_generation_success"] = isinstance(answer, str) and bool(answer.strip())
    except Exception as error:
        record["latency_seconds"] = round(time.perf_counter() - start_time, 4)
        log_text = log_buffer.getvalue()
        extracted_sql = _extract_generated_sql_from_log(log_text)
        if extracted_sql:
            record["generated_sql"] = extracted_sql

        failed_stage = _classify_failure_stage(log_text, error)
        if failed_stage == "sql_validation":
            record["sql_generation_success"] = True
        elif failed_stage == "sql_execution":
            record["sql_generation_success"] = True
            record["sql_validation_success"] = True
        elif failed_stage == "answer_generation":
            record["sql_generation_success"] = True
            record["sql_validation_success"] = True
            record["sql_execution_success"] = True

        record["error"] = f"{failed_stage}: {error}"
        if gold_error:
            record["error"] = f"{gold_error} | {record['error']}"
        return record

    # Step 3: Compare database results.
    if gold_error is not None or expected_rows is None:
        record["result_correct"] = None
        record["error"] = gold_error
    else:
        try:
            ordered = is_ordered_query(case["gold_sql"])
            actual_rows = agent_response.get("results", [])
            record["result_correct"] = compare_results(
                actual_rows,
                expected_rows,
                ordered=ordered,
            )
        except Exception as error:
            record["result_correct"] = False
            record["error"] = f"result_comparison: {error}"

    # Step 4: Deterministic answer check (only when result matched & answer exists).
    if record["result_correct"] is True and record["answer_generation_success"] and expected_rows is not None:
        try:
            record["answer_correct"] = check_answer_correctness(
                agent_response.get("answer"),
                expected_rows,
            )
        except Exception:
            record["answer_correct"] = "not_evaluated"

    return record


def _safe_rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, 4)


def _format_ratio(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "N/A"
    return f"{numerator}/{denominator}"


def _compute_group_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    gen_ok = sum(1 for r in records if r.get("sql_generation_success"))
    val_ok = sum(1 for r in records if r.get("sql_validation_success"))
    val_rejected = gen_ok - val_ok
    exec_ok = sum(1 for r in records if r.get("sql_execution_success"))

    result_eval_records = [
        r for r in records
        if r.get("sql_execution_success") and r.get("result_correct") is not None
    ]
    result_evaluated = len(result_eval_records)
    result_correct = sum(1 for r in result_eval_records if r.get("result_correct") is True)

    ans_gen_ok = sum(1 for r in records if r.get("answer_generation_success"))

    ans_eval_records = [
        r for r in records
        if isinstance(r.get("answer_correct"), bool)
    ]
    ans_evaluated = len(ans_eval_records)
    ans_correct = sum(1 for r in ans_eval_records if r.get("answer_correct") is True)

    avg_latency = (
        round(sum(float(r.get("latency_seconds", 0.0)) for r in records) / total, 2)
        if total > 0
        else None
    )

    return {
        "total_questions": total,
        "sql_generation_success": gen_ok,
        "sql_generation_success_rate": _safe_rate(gen_ok, total),
        "sql_validation_success": val_ok,
        "sql_validation_rejected": val_rejected,
        "sql_validation_success_rate": _safe_rate(val_ok, gen_ok),
        "sql_execution_success": exec_ok,
        "sql_execution_success_rate": _safe_rate(exec_ok, val_ok),
        "result_evaluated": result_evaluated,
        "result_correct": result_correct,
        "result_accuracy": _safe_rate(result_correct, result_evaluated),
        "answer_generation_success": ans_gen_ok,
        "answer_generation_success_rate": _safe_rate(ans_gen_ok, exec_ok),
        "answer_evaluated": ans_evaluated,
        "answer_correct": ans_correct,
        "answer_accuracy": _safe_rate(ans_correct, ans_evaluated),
        "average_latency_seconds": avg_latency,
    }


def compute_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute overall and difficulty-wise evaluation metrics."""
    overall = _compute_group_metrics(records)
    by_difficulty = {
        difficulty: _compute_group_metrics(
            [r for r in records if r.get("difficulty") == difficulty]
        )
        for difficulty in DIFFICULTIES
    }
    return {
        "overall": overall,
        "by_difficulty": by_difficulty,
    }


def format_report(metrics: dict[str, Any]) -> str:
    """Render a readable terminal evaluation report."""
    overall = metrics["overall"]
    by_difficulty = metrics["by_difficulty"]
    avg_latency_text = (
        f"{overall['average_latency_seconds']:.2f} seconds"
        if overall["average_latency_seconds"] is not None
        else "N/A"
    )

    lines = [
        "=" * 52,
        "TEXT-TO-SQL AGENT EVALUATION REPORT",
        "=" * 52,
        "",
        f"Total Questions: {overall['total_questions']}",
        "",
        f"SQL Generation Success: {_format_ratio(overall['sql_generation_success'], overall['total_questions'])}",
        f"SQL Validation Success: {_format_ratio(overall['sql_validation_success'], overall['sql_generation_success'])}"
        f" (rejected: {overall['sql_validation_rejected']})",
        f"SQL Execution Success: {_format_ratio(overall['sql_execution_success'], overall['sql_validation_success'])}",
        f"Result Accuracy: {_format_ratio(overall['result_correct'], overall['result_evaluated'])}",
        f"Answer Generation Success: {_format_ratio(overall['answer_generation_success'], overall['sql_execution_success'])}",
        f"Answer Accuracy (deterministic subset): {_format_ratio(overall['answer_correct'], overall['answer_evaluated'])}",
        "",
        f"Average Latency: {avg_latency_text}",
        "",
        "-" * 52,
        "DIFFICULTY-WISE PERFORMANCE",
        "-" * 52,
    ]

    for difficulty in DIFFICULTIES:
        stats = by_difficulty[difficulty]
        diff_latency = (
            f"{stats['average_latency_seconds']:.2f}s"
            if stats["average_latency_seconds"] is not None
            else "N/A"
        )
        lines.extend(
            [
                "",
                f"{difficulty.capitalize()}:",
                f"Questions: {stats['total_questions']}",
                f"SQL Generation Success: {_format_ratio(stats['sql_generation_success'], stats['total_questions'])}",
                f"SQL Validation Success: {_format_ratio(stats['sql_validation_success'], stats['sql_generation_success'])}",
                f"SQL Execution Success: {_format_ratio(stats['sql_execution_success'], stats['sql_validation_success'])}",
                f"Result Accuracy: {_format_ratio(stats['result_correct'], stats['result_evaluated'])}",
                f"Answer Generation Success: {_format_ratio(stats['answer_generation_success'], stats['sql_execution_success'])}",
                f"Average Latency: {diff_latency}",
            ]
        )

    lines.extend(
        [
            "",
            "-" * 52,
            "EVALUATION COMPLETED",
            "-" * 52,
        ]
    )
    return "\n".join(lines)


def run_evaluation(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    output_path: Path = RESULTS_PATH,
    agent_fn: Callable[[str], dict[str, Any]] = ask_question,
    gold_executor: Callable[[str], tuple[list[str], list[tuple[Any, ...]]]] = execute_gold_sql,
) -> dict[str, Any]:
    """Run the full benchmark, save JSON results, and return the payload."""
    cases = load_dataset(dataset_path)
    validate_dataset(cases)

    records: list[dict[str, Any]] = []
    for index, case in enumerate(cases, start=1):
        print(f"[{index}/{len(cases)}] Evaluating {case['id']} ({case['difficulty']})...")
        record = evaluate_case(case, agent_fn=agent_fn, gold_executor=gold_executor)
        status = "PASS" if record["result_correct"] is True else "FAIL"
        print(f"    -> {status} ({record['latency_seconds']:.2f}s)" + (f" | {record['error']}" if record["error"] else ""))
        records.append(record)

    metrics = compute_metrics(records)
    payload = {
        "summary": metrics["overall"],
        "by_difficulty": metrics["by_difficulty"],
        "results": records,
    }

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2, ensure_ascii=False)

    return payload


def main() -> None:
    payload = run_evaluation()
    print()
    print(format_report({"overall": payload["summary"], "by_difficulty": payload["by_difficulty"]}))
    print(f"\nDetailed results saved to: {RESULTS_PATH}")


if __name__ == "__main__":
    main()
