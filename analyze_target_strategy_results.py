from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent

RESULTS_PATH = (
    PROJECT_ROOT
    / "evaluation_reports"
    / "target_strategy_experiment"
    / "validation_results.csv"
)

REQUIRED_COLUMNS = {
    "status",
    "dataset",
    "strategy",
    "model_name",
    "clipped_macro_mae",
    "raw_macro_mae",
}


def main():
    if not RESULTS_PATH.is_file():
        raise FileNotFoundError(
            f"Validation results file not found: {RESULTS_PATH}"
        )

    df = pd.read_csv(RESULTS_PATH)

    missing_columns = REQUIRED_COLUMNS.difference(df.columns)
    if missing_columns:
        raise ValueError(
            "Validation results are missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    successful = df.loc[df["status"].eq("success")].copy()

    print("=== TARGET STRATEGY EXPERIMENT RESULTS ===")
    print(f"Source: {RESULTS_PATH}")
    print(f"Total records: {len(df)}")
    print(f"Successful records: {len(successful)}")

    if successful.empty:
        print("\nNo successful experiment records were found.")
        return 0

    experiment_keys = ["dataset", "strategy", "model_name"]

    if successful[experiment_keys].isna().any().any():
        raise ValueError(
            "Successful experiment records contain missing "
            "dataset, strategy, or model identifiers."
        )

    allowed_strategies = {"capped", "uncapped"}
    unexpected_strategies = (
        set(successful["strategy"].unique()) - allowed_strategies
    )

    if unexpected_strategies:
        raise ValueError(
            "Unexpected target strategies: "
            + ", ".join(sorted(unexpected_strategies))
        )

    metric_columns = ["clipped_macro_mae", "raw_macro_mae"]

    for column in metric_columns:
        successful[column] = pd.to_numeric(
            successful[column],
            errors="raise",
        )

    if successful[metric_columns].isna().any().any():
        raise ValueError(
            "Successful experiment records contain missing MAE values."
        )

    import math

    if not all(
        math.isfinite(value)
        for value in successful[metric_columns].to_numpy().flat
    ):
        raise ValueError(
            "Successful experiment records contain infinite MAE values."
        )


    duplicates = successful.duplicated(
        subset=experiment_keys,
        keep=False,
    )

    if duplicates.any():
        duplicate_records = successful.loc[
            duplicates,
            experiment_keys,
        ].sort_values(experiment_keys)

        raise ValueError(
            "Duplicate successful experiment records detected. "
            "Resolve their meaning before comparing results:\n"
            + duplicate_records.to_string(index=False)
        )

    print("\n=== BEST MODEL PER DATASET AND STRATEGY ===")

    best = (
        successful
        .sort_values("clipped_macro_mae", kind="stable")
        .drop_duplicates(
            subset=["dataset", "strategy"],
            keep="first",
        )
        .sort_values(["dataset", "strategy"])
    )

    print(
        best[
            [
                "dataset",
                "strategy",
                "model_name",
                "clipped_macro_mae",
                "raw_macro_mae",
            ]
        ].round(4).to_string(index=False)
    )

    print("\n=== TARGET STRATEGY COMPARISON ===")

    for dataset in sorted(successful["dataset"].unique()):
        subset = successful.loc[
            successful["dataset"].eq(dataset)
        ]

        capped = subset.loc[subset["strategy"].eq("capped")]
        uncapped = subset.loc[subset["strategy"].eq("uncapped")]

        print(f"\n{dataset}")

        comparison = capped.merge(
            uncapped,
            on=["dataset", "model_name"],
            suffixes=("_capped", "_uncapped"),
            how="inner",
            validate="one_to_one",
        )

        if comparison.empty:
            print("No matching capped and uncapped model results.")
            continue

        for _, row in comparison.iterrows():
            uncapped_improvement = (
                row["clipped_macro_mae_capped"]
                - row["clipped_macro_mae_uncapped"]
            )

            print(
                f"{row['model_name']:<22} "
                f"Capped={row['clipped_macro_mae_capped']:.4f} | "
                f"Uncapped={row['clipped_macro_mae_uncapped']:.4f} | "
                f"Uncapped improvement={uncapped_improvement:+.4f}"
            )

    print("\n=== RAW VS CLIPPED PERFORMANCE ===")

    for _, row in successful.iterrows():
        clipping_delta = (
            row["clipped_macro_mae"]
            - row["raw_macro_mae"]
        )

        print(
            f"{row['dataset']} | {row['model_name']:<22} | "
            f"{row['strategy']:<8} | "
            f"Clipped - Raw MAE={clipping_delta:+.4f}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
