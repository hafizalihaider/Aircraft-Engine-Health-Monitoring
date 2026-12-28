
import json
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parent / "models" / "comparison_reports"

DATASETS = ["FD001", "FD002", "FD003", "FD004"]


def load_report(dataset):
    report_path = REPORT_DIR / f"{dataset}_comparison.json"

    if not report_path.exists():
        raise FileNotFoundError(f"Comparison report not found: {report_path}")

    with report_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def print_dataset_comparison(dataset):
    report = load_report(dataset)

    selected_slug = report["selected_slug"]
    candidates = report["candidates"]

    print("\n" + "=" * 105)
    print(f" DATASET: {dataset} | VALIDATION MODEL COMPARISON")
    print("=" * 105)

    print(
        f"{'Model':<22}"
        f"{'Macro MAE':>13}"
        f"{'Macro RMSE':>14}"
        f"{'Pooled MAE':>14}"
        f"{'Pooled RMSE':>15}"
        f"{'Selection':>15}"
    )

    print("-" * 105)

    # Sort candidates by macro engine MAE
    candidates = sorted(
        candidates,
        key=lambda model: (
            model["macro_mae"],
            model["macro_rmse"],
            model["model_slug"]
        )
    )

    for model in candidates:
        selected = (
            "SELECTED"
            if model["model_slug"] == selected_slug
            else "-"
        )

        print(
            f"{model['model_name']:<22}"
            f"{model['macro_mae']:>13.4f}"
            f"{model['macro_rmse']:>14.4f}"
            f"{model['pooled_mae']:>14.4f}"
            f"{model['pooled_rmse']:>15.4f}"
            f"{selected:>15}"
        )

    print("-" * 105)
    print(f"Selected model: {report['selected_model']}")
    print(f"Selection metric: {report['methodology']['selection_metric']}")
    print(f"Validation engines: {report['methodology']['validation_engine_count']}")
    print(f"Training engines: {report['methodology']['training_engine_count']}")


def main():
    print("\n" + "=" * 105)
    print("              AIRCRAFT ENGINE HEALTH MONITORING")
    print("              AUTOMATIC MODEL SELECTION REPORT")
    print("=" * 105)

    try:
        for dataset in DATASETS:
            print_dataset_comparison(dataset)

        print("\n" + "=" * 105)
        print("                  FINAL SELECTED MODELS")
        print("=" * 105)

        for dataset in DATASETS:
            report = load_report(dataset)
            print(f"{dataset:<15}: {report['selected_model']}")

        print("=" * 105)
        print("Report generated from existing validation JSON files.")
        print("No model training or retraining was performed.")
        print("=" * 105)

    except (FileNotFoundError, KeyError, json.JSONDecodeError) as error:
        print(f"\nERROR: Unable to generate comparison report: {error}")


if __name__ == "__main__":
    main()
