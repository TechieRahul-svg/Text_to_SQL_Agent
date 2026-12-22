import json
from pathlib import Path

import pytest

from check_dataset import DEFAULT_DATASET_PATH, load_dataset, validate_dataset
from evaluation.eval import (
    check_answer_correctness,
    compare_results,
    compute_metrics,
    evaluate_case,
    format_report,
    is_ordered_query,
    values_equal,
)


def _make_valid_cases() -> list[dict]:
    cases = []
    for prefix, difficulty in (("E", "easy"), ("M", "medium"), ("H", "hard")):
        for i in range(1, 11):
            cases.append(
                {
                    "id": f"{prefix}{i:02d}",
                    "difficulty": difficulty,
                    "question": f"Sample {difficulty} question {i}?",
                    "gold_sql": "SELECT 1",
                }
            )
    return cases


class TestDatasetValidation:
    def test_project_dataset_loads_and_validates(self):
        cases = load_dataset(DEFAULT_DATASET_PATH)
        counts = validate_dataset(cases)
        assert counts == {"total": 30, "easy": 10, "medium": 10, "hard": 10}

    def test_dataset_loading_from_jsonl(self, tmp_path: Path):
        path = tmp_path / "sample.jsonl"
        sample = {"id": "E01", "difficulty": "easy", "question": "Q?", "gold_sql": "SELECT 1"}
        path.write_text(json.dumps(sample) + "\n\n", encoding="utf-8")
        loaded = load_dataset(path)
        assert loaded == [sample]

    def test_dataset_loading_invalid_json(self, tmp_path: Path):
        path = tmp_path / "bad.jsonl"
        path.write_text("{not json}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Invalid JSON"):
            load_dataset(path)

    def test_duplicate_id_detection(self):
        cases = _make_valid_cases()
        cases[1]["id"] = cases[0]["id"]
        with pytest.raises(ValueError, match="Duplicate test case ID"):
            validate_dataset(cases)

    def test_difficulty_distribution_mismatch(self):
        cases = _make_valid_cases()
        cases[0]["difficulty"] = "medium"
        with pytest.raises(ValueError, match="Expected 10 'easy'"):
            validate_dataset(cases)

    def test_invalid_difficulty_value(self):
        cases = _make_valid_cases()
        cases[0]["difficulty"] = "extreme"
        with pytest.raises(ValueError, match="invalid difficulty"):
            validate_dataset(cases)

    def test_wrong_total_count(self):
        cases = _make_valid_cases()[:-1]
        with pytest.raises(ValueError, match="Expected 30"):
            validate_dataset(cases)

    def test_missing_required_field(self):
        cases = _make_valid_cases()
        del cases[0]["gold_sql"]
        with pytest.raises(ValueError, match="missing or has empty"):
            validate_dataset(cases)


class TestResultComparison:
    def test_ignores_column_aliases(self):
        actual = [{"total_artists": 275}]
        expected = [(275,)]
        assert compare_results(actual, expected, ordered=False) is True

    def test_numeric_floating_point_tolerance(self):
        assert values_equal(523.0600001, 523.06) is True
        assert values_equal(523.06, 523.07) is False
        assert compare_results([{"Total": 523.0600000001}], [(523.06,)], ordered=True) is True

    def test_bool_does_not_match_int(self):
        assert values_equal(True, 1) is False
        assert values_equal(False, 0) is False

    def test_null_value_comparison(self):
        assert values_equal(None, None) is True
        assert values_equal(None, 0) is False
        assert values_equal(None, "") is False
        assert compare_results(
            [{"a": "x", "b": None}, {"a": "y", "b": 1}],
            [("y", 1), ("x", None)],
            ordered=False,
        ) is True
        assert compare_results(
            [{"a": "x", "b": None}],
            [("x", "")],
            ordered=False,
        ) is False

    def test_unordered_results_with_duplicates(self):
        actual = [{"v": 1}, {"v": 2}, {"v": 1}]
        expected = [(2,), (1,), (1,)]
        assert compare_results(actual, expected, ordered=False) is True

        expected_mismatch = [(2,), (2,), (1,)]
        assert compare_results(actual, expected_mismatch, ordered=False) is False

    def test_ordered_results_enforce_order(self):
        actual = [{"name": "B"}, {"name": "A"}]
        expected = [("A",), ("B",)]
        assert compare_results(actual, expected, ordered=True) is False
        assert compare_results(actual, expected, ordered=False) is True

    def test_row_and_column_count_mismatch(self):
        assert compare_results([{"a": 1}], [(1,), (2,)], ordered=False) is False
        assert compare_results([{"a": 1, "b": 2}], [(1,)], ordered=False) is False

    def test_is_ordered_query_detection(self):
        assert is_ordered_query("SELECT Name FROM genres ORDER BY Name ASC") is True
        assert is_ordered_query("SELECT COUNT(*) FROM artists") is False


class TestAnswerCheck:
    def test_scalar_number_with_commas(self):
        assert check_answer_correctness("There are 3,503 tracks.", [(3503,)]) is True
        assert check_answer_correctness("There are 100 tracks.", [(3503,)]) is False

    def test_single_row_string_and_float(self):
        assert check_answer_correctness("USA spent $523.06 in total.", [("USA", 523.06)]) is True
        assert check_answer_correctness("Iron\u202fMaiden –\u202f$138.60", [("Iron Maiden", 138.6)]) is True
        assert check_answer_correctness("Canada spent $523.06.", [("USA", 523.06)]) is False

    def test_multi_row_returns_not_evaluated(self):
        assert check_answer_correctness("Rock and Jazz", [("Rock",), ("Jazz",)]) == "not_evaluated"

    def test_empty_answer_returns_not_evaluated(self):
        assert check_answer_correctness("", [(1,)]) == "not_evaluated"


class TestMetricsAndFailureHandling:
    def test_evaluate_case_success(self):
        case = {
            "id": "E01",
            "difficulty": "easy",
            "question": "How many artists are there?",
            "gold_sql": "SELECT COUNT(*) FROM artists",
        }

        def fake_agent(question: str):
            return {
                "question": question,
                "sql": "SELECT COUNT(*) FROM artists LIMIT 100",
                "results": [{"COUNT(*)": 275}],
                "answer": "There are 275 artists.",
                "row_count": 1,
                "truncated": False,
            }

        result = evaluate_case(
            case,
            agent_fn=fake_agent,
            gold_executor=lambda sql: (["c"], [(275,)]),
        )
        assert result["sql_generation_success"] is True
        assert result["sql_validation_success"] is True
        assert result["sql_execution_success"] is True
        assert result["result_correct"] is True
        assert result["answer_generation_success"] is True
        assert result["answer_correct"] is True
        assert result["error"] is None
        assert result["latency_seconds"] >= 0.0

    def test_evaluate_case_generation_failure(self):
        case = {
            "id": "E02",
            "difficulty": "easy",
            "question": "Fail gen",
            "gold_sql": "SELECT 1",
        }

        def fake_agent(question: str):
            print("\n[1/4] Generating SQL...")
            raise RuntimeError("Unable to process your question: API down")

        result = evaluate_case(
            case,
            agent_fn=fake_agent,
            gold_executor=lambda sql: (["x"], [(1,)]),
        )
        assert result["sql_generation_success"] is False
        assert result["sql_validation_success"] is False
        assert result["sql_execution_success"] is False
        assert result["result_correct"] is False
        assert result["answer_generation_success"] is False
        assert "sql_generation" in result["error"]

    def test_evaluate_case_validation_rejection_preserves_generation_status(self):
        case = {
            "id": "M01",
            "difficulty": "medium",
            "question": "Drop table",
            "gold_sql": "SELECT 1",
        }

        def fake_agent(question: str):
            print("\n[1/4] Generating SQL...")
            print("\nGenerated SQL:")
            print("DROP TABLE artists")
            print("\n[2/4] Validating SQL...")
            raise RuntimeError("Unable to process your question: Only SELECT-based queries are allowed.")

        result = evaluate_case(
            case,
            agent_fn=fake_agent,
            gold_executor=lambda sql: (["x"], [(1,)]),
        )
        assert result["generated_sql"] == "DROP TABLE artists"
        assert result["sql_generation_success"] is True
        assert result["sql_validation_success"] is False
        assert result["sql_execution_success"] is False
        assert "sql_validation" in result["error"]

    def test_evaluate_case_execution_failure_preserves_validation_status(self):
        case = {
            "id": "H01",
            "difficulty": "hard",
            "question": "Bad column",
            "gold_sql": "SELECT 1",
        }

        def fake_agent(question: str):
            print("\n[1/4] Generating SQL...")
            print("\nGenerated SQL:")
            print("SELECT bad_col FROM artists")
            print("\n[2/4] Validating SQL...")
            print("\n[3/4] Executing SQL...")
            raise RuntimeError("Unable to process your question: Database execution failed: no such column")

        result = evaluate_case(
            case,
            agent_fn=fake_agent,
            gold_executor=lambda sql: (["x"], [(1,)]),
        )
        assert result["generated_sql"] == "SELECT bad_col FROM artists"
        assert result["sql_generation_success"] is True
        assert result["sql_validation_success"] is True
        assert result["sql_execution_success"] is False
        assert "sql_execution" in result["error"]

    def test_evaluate_case_answer_failure_preserves_execution_status(self):
        case = {
            "id": "E03",
            "difficulty": "easy",
            "question": "Answer crash",
            "gold_sql": "SELECT 1",
        }

        def fake_agent(question: str):
            print("\n[1/4] Generating SQL...")
            print("\nGenerated SQL:")
            print("SELECT 1")
            print("\n[2/4] Validating SQL...")
            print("\n[3/4] Executing SQL...")
            print("\n[4/4] Generating answer...")
            raise RuntimeError("Unable to process your question: LLM timeout")

        result = evaluate_case(
            case,
            agent_fn=fake_agent,
            gold_executor=lambda sql: (["x"], [(1,)]),
        )
        assert result["sql_generation_success"] is True
        assert result["sql_validation_success"] is True
        assert result["sql_execution_success"] is True
        assert result["answer_generation_success"] is False
        assert "answer_generation" in result["error"]

    def test_compute_metrics_and_zero_denominators(self):
        records = [
            {
                "difficulty": "easy",
                "sql_generation_success": True,
                "sql_validation_success": True,
                "sql_execution_success": True,
                "result_correct": True,
                "answer_generation_success": True,
                "answer_correct": True,
                "latency_seconds": 2.0,
            },
            {
                "difficulty": "medium",
                "sql_generation_success": True,
                "sql_validation_success": False,
                "sql_execution_success": False,
                "result_correct": False,
                "answer_generation_success": False,
                "answer_correct": "not_evaluated",
                "latency_seconds": 4.0,
            },
        ]
        metrics = compute_metrics(records)
        overall = metrics["overall"]
        assert overall["total_questions"] == 2
        assert overall["sql_generation_success"] == 2
        assert overall["sql_validation_success"] == 1
        assert overall["sql_validation_rejected"] == 1
        assert overall["sql_validation_success_rate"] == 0.5
        assert overall["sql_execution_success"] == 1
        assert overall["result_correct"] == 1
        assert overall["result_accuracy"] == 1.0
        assert overall["average_latency_seconds"] == 3.0

        # Hard has 0 questions -> rates must be None and report shows N/A.
        hard = metrics["by_difficulty"]["hard"]
        assert hard["total_questions"] == 0
        assert hard["sql_generation_success_rate"] is None
        assert hard["result_accuracy"] is None
        assert hard["average_latency_seconds"] is None

        report = format_report(metrics)
        assert "SQL Generation Success: 2/2" in report
        assert "SQL Validation Success: 1/2 (rejected: 1)" in report
        assert "Average Latency: 3.00 seconds" in report
        assert "N/A" in report
