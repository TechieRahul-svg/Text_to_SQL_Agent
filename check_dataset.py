import json
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_DATASET_PATH = Path(__file__).resolve().parent / "evaluation" / "tests.jsonl"
REQUIRED_FIELDS = ("id", "difficulty", "question", "gold_sql")
EXPECTED_TOTAL = 30
EXPECTED_COUNTS = {
    "easy": 10,
    "medium": 10,
    "hard": 10,
}


def load_dataset(dataset_path: Path = DEFAULT_DATASET_PATH) -> list[dict[str, Any]]:
    """Load all JSONL test cases from the dataset file."""
    path = Path(dataset_path)
    if not path.exists():
        raise FileNotFoundError(f"Evaluation dataset not found: {path}")

    cases: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, raw_line in enumerate(file, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON on line {line_number}: {error}"
                ) from error

            if not isinstance(record, dict):
                raise ValueError(
                    f"Line {line_number} must contain a JSON object."
                )

            cases.append(record)

    return cases


def validate_dataset(cases: list[dict[str, Any]]) -> dict[str, int]:
    """Validate dataset schema, uniqueness, total count, and difficulty split."""
    if not cases:
        raise ValueError("Evaluation dataset is empty.")

    seen_ids: set[str] = set()
    difficulty_counts: Counter[str] = Counter()

    for index, case in enumerate(cases, start=1):
        missing = [
            field
            for field in REQUIRED_FIELDS
            if field not in case or not isinstance(case[field], str) or not case[field].strip()
        ]
        if missing:
            raise ValueError(
                f"Test case #{index} is missing or has empty required fields: {missing}"
            )

        case_id = case["id"].strip()
        if case_id in seen_ids:
            raise ValueError(f"Duplicate test case ID detected: {case_id}")
        seen_ids.add(case_id)

        difficulty = case["difficulty"].strip().lower()
        if difficulty not in EXPECTED_COUNTS:
            raise ValueError(
                f"Test case {case_id} has invalid difficulty '{case['difficulty']}'. "
                f"Expected one of: {sorted(EXPECTED_COUNTS)}."
            )
        difficulty_counts[difficulty] += 1

    if len(cases) != EXPECTED_TOTAL:
        raise ValueError(
            f"Expected {EXPECTED_TOTAL} test cases, found {len(cases)}."
        )

    for difficulty, expected in EXPECTED_COUNTS.items():
        actual = difficulty_counts[difficulty]
        if actual != expected:
            raise ValueError(
                f"Expected {expected} '{difficulty}' test cases, found {actual}."
            )

    return {
        "total": len(cases),
        "easy": difficulty_counts["easy"],
        "medium": difficulty_counts["medium"],
        "hard": difficulty_counts["hard"],
    }


def main() -> None:
    print("EVALUATION DATASET VALIDATION\n")

    cases = load_dataset()
    counts = validate_dataset(cases)

    print(f"Total test cases: {counts['total']}")
    print(f"Easy: {counts['easy']}")
    print(f"Medium: {counts['medium']}")
    print(f"Hard: {counts['hard']}")
    print("\nDATASET VALIDATION SUCCESSFUL!")


if __name__ == "__main__":
    main()
