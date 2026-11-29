"""Evaluate the frozen historical final-test protocol."""

from datetime import date
import hashlib
import json

import duckdb

from baseline_delay import PROJECT, EXPECTED_SHA, build_pairs
from train_delay_model import (
    FEATURE_POLICY,
    MedianChangeModel,
    evaluate,
    feature_rows,
)

TRAIN_START = date(2025, 11, 17)
TEST_START = date(2025, 12, 6)
TEST_END = date(2025, 12, 8)
TEST_DAYS = (date(2025, 12, 6), date(2025, 12, 7))


def score_group(rows, model):
    baseline = evaluate(rows, lambda row: row["initial"])
    learned = evaluate(rows, model.predict)

    baseline_mae = baseline["mae_minutes"]
    model_mae = learned["mae_minutes"]
    improvement = baseline_mae - model_mae

    return {
        "examples": len(rows),
        "persistence_mae": baseline_mae,
        "model_mae": model_mae,
        "improvement_minutes": improvement,
        "improvement_percent": (
            100 * improvement / baseline_mae
            if baseline_mae != 0
            else None
        ),
        "horizon_minutes": {
            "minimum": min(row["horizon"] for row in rows) / 60,
            "maximum": max(row["horizon"] for row in rows) / 60,
        },
    }


def evaluate_frozen(rows):
    """Fit exactly once, using only the specified training dates."""
    training = [
        row for row in rows
        if TRAIN_START <= row["day"] < TEST_START
    ]
    testing = [
        row for row in rows
        if TEST_START <= row["day"] < TEST_END
    ]

    if not training:
        raise ValueError("No eligible training examples.")

    for day in TEST_DAYS:
        if not any(row["day"] == day for row in testing):
            raise ValueError(f"No eligible test examples for {day}.")

    model = MedianChangeModel(
        use_history=True,
        min_count=30,
    ).fit(training)

    # This same fitted model scores both days.
    return {
        "training_examples": len(training),
        "parameters": model.parameters(),
        "overall": score_group(testing, model),
        "by_day": {
            str(day): score_group(
                [row for row in testing if row["day"] == day],
                model,
            )
            for day in TEST_DAYS
        },
    }


def anchor_counts(connection, start, end):
    counts = dict(connection.execute(
        """
        SELECT eligibility, count(*)
        FROM pairs
        WHERE service_date >= ? AND service_date < ?
        GROUP BY eligibility
        ORDER BY eligibility
        """,
        [start, end],
    ).fetchall())

    return {
        "numeric_anchors": sum(counts.values()),
        "eligible": counts.get("eligible", 0),
        "exclusions": {
            reason: count
            for reason, count in counts.items()
            if reason != "eligible"
        },
    }


def run():
    archive = PROJECT / "data/raw/historical-review/2025.parquet"
    plan = PROJECT / "docs/FINAL_TEST_PLAN.md"
    output = PROJECT / "data/processed/historical_final_test.json"

    archive_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive_sha != EXPECTED_SHA:
        raise ValueError("Archive differs from the reviewed dataset.")

    plan_sha = hashlib.sha256(plan.read_bytes()).hexdigest()

    with duckdb.connect() as connection:
        connection.execute(
            """
            CREATE TABLE observations AS
            SELECT
                service_date,
                train_number,
                CAST(service_date AS DATE) + CAST(time AS TIME) AS stamp,
                lateness
            FROM read_parquet(?)
            WHERE service_date >= ? AND service_date < ?
              AND CAST(time AS TIME) >= TIME '06:00:00'
              AND CAST(time AS TIME) < TIME '22:00:00'
            """,
            [str(archive), TRAIN_START, TEST_END],
        )

        duplicates = connection.execute(
            """
            SELECT count(*) FROM (
                SELECT service_date, train_number, stamp
                FROM observations
                GROUP BY ALL
                HAVING count(*) > 1
            )
            """
        ).fetchone()[0]

        if duplicates:
            raise ValueError("Duplicate observation keys require review.")

        # Matching remains within the same date and train.
        build_pairs(connection)
        rows = feature_rows(connection)

        report = evaluate_frozen(rows)
        report["test_anchor_counts"] = anchor_counts(
            connection, TEST_START, TEST_END
        )
        report["daily_anchor_counts"] = {
            str(day): anchor_counts(
                connection,
                day,
                date.fromordinal(day.toordinal() + 1),
            )
            for day in TEST_DAYS
        }

    if report["test_anchor_counts"]["eligible"] != report["overall"]["examples"]:
        raise ValueError("Eligible anchor and scored example counts disagree.")

    report.update({
        "archive_sha256": archive_sha,
        "plan_sha256": plan_sha,
        "feature_policy": FEATURE_POLICY,
        "training_start_inclusive": str(TRAIN_START),
        "training_end_exclusive": str(TEST_START),
        "test_start_inclusive": str(TEST_START),
        "test_end_exclusive": str(TEST_END),
        "matching": (
            "First stored update at or after +8 minutes, through +12 "
            "inclusive; existing numeric and intervening-status rules."
        ),
        "limitations": [
            "Two weekend dates; overlapping examples are not independent.",
            "Archive omits unchanged reports.",
            "Reported delays, not verified station arrivals.",
            "Historical route linkage is unavailable.",
            "This does not establish live-feed accuracy.",
            "Model choices were informed by development results.",
        ],
    })

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)

    print(f"Training examples: {report['training_examples']:,}")
    for label, result in [
        *report["by_day"].items(),
        ("Overall", report["overall"]),
    ]:
        print(
            f"{label} | n={result['examples']} | "
            f"persistence={result['persistence_mae']:.4f} | "
            f"model={result['model_mae']:.4f} | "
            f"improvement={result['improvement_minutes']:+.4f} min"
        )

    print("\nTest anchor counts:")
    print(json.dumps(report["test_anchor_counts"], indent=2))
    print(f"\nSaved: {output}")
    print("Historical final-test dates have now been scored.")
    print("Existing demo model unchanged. No live predictions enabled.")


if __name__ == "__main__":
    run()