"""Display saved final-test results without training or archive access."""

import json
import math
from pathlib import Path

import streamlit as st


REPORT_PATH = (
    Path(__file__).resolve().parent
    / "docs/HISTORICAL_FINAL_TEST_RESULTS.json"
)


def load_final_report():
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    daily = report["by_day"]

    if set(daily) != {"2025-12-06", "2025-12-07"}:
        raise ValueError("Expected the two frozen historical test dates.")

    groups = [report["overall"], *daily.values()]

    for group in groups:
        count = group["examples"]
        if type(count) is not int or count <= 0:
            raise ValueError("Invalid example count.")

        for field in ("persistence_mae", "model_mae"):
            value = group[field]
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError("Invalid MAE.")

    total = sum(group["examples"] for group in daily.values())
    if total != report["overall"]["examples"]:
        raise ValueError("Daily and overall counts disagree.")

    for field in ("persistence_mae", "model_mae"):
        pooled = sum(
            group[field] * group["examples"]
            for group in daily.values()
        ) / total
        if not math.isclose(
            pooled, report["overall"][field], rel_tol=1e-9
        ):
            raise ValueError("Daily and pooled scores disagree.")

    counts = report["test_anchor_counts"]
    if counts["eligible"] != total:
        raise ValueError("Eligible and scored counts disagree.")
    if counts["numeric_anchors"] != (
        total + sum(counts["exclusions"].values())
    ):
        raise ValueError("Anchor counts do not reconcile.")

    return report


def render_final_test():
    st.subheader("Final historical test")

    try:
        report = load_final_report()
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.error("The final-test results bundle is missing or invalid.")
        st.code(str(error))
        return

    overall = report["overall"]
    baseline = overall["persistence_mae"]
    model = overall["model_mae"]
    difference = model - baseline

    st.write(
        "One model trained on November 17–December 5, 2025, "
        "then evaluated on December 6–7 without retraining."
    )

    if difference > 0:
        st.warning(
            "The model did not outperform persistence overall "
            "on the reserved historical test dates."
        )
    elif difference < 0:
        st.info("The model reduced MAE on these two historical test dates.")
    else:
        st.info("The model and persistence had equal pooled MAE.")

    first, second, third = st.columns(3)
    first.metric("Test examples", f"{overall['examples']:,}")
    second.metric("Persistence MAE", f"{baseline:.4f} min")
    third.metric("Model MAE", f"{model:.4f} min")

    if baseline > 0:
        direction = "higher" if difference > 0 else "lower"
        if difference != 0:
            st.write(
                f"Model error was **{abs(difference):.4f} minutes "
                f"({100 * abs(difference) / baseline:.2f}%) {direction}** "
                "than persistence."
            )

    st.dataframe(
        [
            {
                "Test date": day,
                "Examples": result["examples"],
                "Persistence MAE (min)": result["persistence_mae"],
                "Model MAE (min)": result["model_mae"],
            }
            for day, result in sorted(report["by_day"].items())
        ],
        hide_index=True,
        width="stretch",
    )

    with st.expander("Final-test coverage and limitations"):
        counts = report["test_anchor_counts"]
        st.write(
            f"{counts['numeric_anchors']:,} numeric anchors; "
            f"{counts['eligible']:,} eligible examples."
        )
        st.write("Exclusions:", counts["exclusions"])
        st.write(
            "Observed outcome horizon in minutes:",
            overall["horizon_minutes"],
        )
        for limitation in report["limitations"]:
            st.markdown(f"- {limitation}")
        st.write(
            "These dates have now been scored. Changes informed by "
            "these results require new evaluation data."
        )

    st.caption(
        "Historical outcomes are stored updates 8–12 minutes later. "
        "Live evaluation uses a different 10–12-minute snapshot target. "
        "Their MAEs should not be treated as directly comparable."
    )