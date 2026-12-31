import json
import math
import sys
from pathlib import Path

REPORT_DIR = (
    Path(__file__).resolve().parent
    / "models"
    / "comparison_reports"
)

DATASETS = ["FD001", "FD002", "FD003", "FD004"]

REQUIRED_CANDIDATE_FIELDS = (
    "model_name",
    "model_slug",
    "macro_mae",
    "macro_rmse",
    "pooled_mae",
    "pooled_rmse",
    "engine_count",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_report(dataset):
    report_path = REPORT_DIR / f"{dataset}_comparison.json"

    if not report_path.is_file():
        raise FileNotFoundError(
            f"Comparison report not found: {report_path}"
        )

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    require(
        isinstance(report, dict),
        f"{dataset}: report root must be a JSON object.",
    )

    require(
        report.get("dataset") == dataset,
        f"{dataset}: report dataset identity mismatch.",
    )

    methodology = report.get("methodology")

    require(
        isinstance(methodology, dict),
        f"{dataset}: methodology must be an object.",
    )

    require(
        methodology.get("selection_metric") == "macro_engine_mae",
        f"{dataset}: unexpected experimental comparison metric.",
    )

    winner = report.get("experimental_winner")
    winner_slug = report.get("experimental_winner_slug")

    require(
        isinstance(winner, str) and bool(winner.strip()),
        f"{dataset}: invalid experimental winner name.",
    )

    require(
        isinstance(winner_slug, str) and bool(winner_slug.strip()),
        f"{dataset}: invalid experimental winner slug.",
    )

    candidates = report.get("candidates")

    require(
        isinstance(candidates, list) and bool(candidates),
        f"{dataset}: candidates must be a non-empty list.",
    )

    candidate_count = report.get("candidate_count")

    require(
        isinstance(candidate_count, int)
        and not isinstance(candidate_count, bool)
        and candidate_count == len(candidates),
        f"{dataset}: candidate count does not match candidate records.",
    )

    seen_slugs = set()

    for index, candidate in enumerate(candidates):
        require(
            isinstance(candidate, dict),
            f"{dataset}: candidate {index} must be an object.",
        )

        for field in REQUIRED_CANDIDATE_FIELDS:
            require(
                field in candidate,
                f"{dataset}: candidate {index} missing '{field}'.",
            )

        name = candidate["model_name"]
        slug = candidate["model_slug"]

        require(
            isinstance(name, str) and bool(name.strip()),
            f"{dataset}: candidate {index} has an invalid model name.",
        )

        require(
            isinstance(slug, str) and bool(slug.strip()),
            f"{dataset}: candidate {index} has an invalid model slug.",
        )

        require(
            slug not in seen_slugs,
            f"{dataset}: duplicate candidate slug '{slug}'.",
        )
        seen_slugs.add(slug)

        for field in (
            "macro_mae",
            "macro_rmse",
            "pooled_mae",
            "pooled_rmse",
        ):
            value = candidate[field]

            require(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0,
                f"{dataset}: invalid {field} for {name}.",
            )

        engine_count = candidate["engine_count"]

        require(
            isinstance(engine_count, int)
            and not isinstance(engine_count, bool)
            and engine_count > 0,
            f"{dataset}: invalid engine count for {name}.",
        )

    winners = [
        candidate
        for candidate in candidates
        if candidate["model_slug"] == winner_slug
    ]

    require(
        len(winners) == 1
        and winners[0]["model_name"] == winner,
        f"{dataset}: experimental winner does not match a candidate.",
    )

    return report


def print_dataset_comparison(dataset, report):
    candidates = report["candidates"]

    print("\n" + "=" * 105)
    print(f" DATASET: {dataset} | EXPERIMENTAL MODEL COMPARISON")
    print("=" * 105)

    print(
        f"{'Model':<22}"
        f"{'Macro MAE':>13}"
        f"{'Macro RMSE':>14}"
        f"{'Pooled MAE':>14}"
        f"{'Pooled RMSE':>15}"
        f"  {'Comparison':>22}"
    )

    print("-" * 105)

    candidates = sorted(
        candidates,
        key=lambda model: (
            model["macro_mae"],
            model["macro_rmse"],
            model["model_slug"],
        ),
    )

    for model in candidates:
        is_winner = (
            model["model_slug"]
            == report["experimental_winner_slug"]
        )

        label = "EXPERIMENTAL WINNER" if is_winner else "-"

        print(
            f"{model['model_name']:<22}"
            f"{model['macro_mae']:>13.4f}"
            f"{model['macro_rmse']:>14.4f}"
            f"{model['pooled_mae']:>14.4f}"
            f"{model['pooled_rmse']:>15.4f}"
            f"  {label:>22}"
        )

    methodology = report["methodology"]

    print("-" * 105)
    print(
        f"Experimental winner: {report['experimental_winner']}"
    )
    print(
        f"Selection metric: {methodology['selection_metric']}"
    )
    print(
        f"Validation engines: "
        f"{methodology['validation_engine_count']}"
    )
    print(
        f"Training engines: "
        f"{methodology['training_engine_count']}"
    )


def main():
    print("\n" + "=" * 105)
    print("              AIRCRAFT ENGINE HEALTH MONITORING")
    print("              EXPERIMENTAL MODEL COMPARISON REPORT")
    print("=" * 105)

    try:
        # Validate every report before displaying partial results.
        reports = {
            dataset: load_report(dataset)
            for dataset in DATASETS
        }

        for dataset in DATASETS:
            print_dataset_comparison(
                dataset,
                reports[dataset],
            )

        print("\n" + "=" * 105)
        print("              EXPERIMENTAL WINNERS BY DATASET")
        print("=" * 105)

        for dataset in DATASETS:
            report = reports[dataset]
            print(
                f"{dataset:<15}: "
                f"{report['experimental_winner']}"
            )

        print("=" * 105)
        print("Reports loaded from existing validation JSON files.")
        print("No model training or retraining was performed.")
        print("Experimental winners do not change production assignments.")
        print("=" * 105)

        return True

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        json.JSONDecodeError,
    ) as error:
        print(
            f"\nERROR: Unable to generate comparison report: "
            f"{type(error).__name__}: {error}"
        )
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)