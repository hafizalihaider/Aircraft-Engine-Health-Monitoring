
import numpy as np
import pandas as pd

path = (
    "evaluation_reports/target_strategy_experiment/"
    "validation_results.csv"
)

df = pd.read_csv(path)

successful = df[df["status"] == "success"].copy()

print("=== BEST MODEL PER DATASET AND STRATEGY ===")

best = (
    successful.sort_values("clipped_macro_mae")
    .groupby(["dataset", "strategy"])
    .first()
)

print(
    best[
        [
            "model_name",
            "clipped_macro_mae",
            "raw_macro_mae",
        ]
    ].round(4).to_string()
)

print("\n=== TARGET STRATEGY COMPARISON ===")

for dataset in sorted(successful["dataset"].unique()):
    subset = successful[successful["dataset"] == dataset]

    capped = subset[subset["strategy"] == "capped"]
    uncapped = subset[subset["strategy"] == "uncapped"]

    print(f"\n{dataset}")

    comparison = capped.merge(
        uncapped,
        on=["dataset", "model_name"],
        suffixes=("_capped", "_uncapped"),
    )

    for _, row in comparison.iterrows():
        improvement = (
            row["clipped_macro_mae_capped"]
            - row["clipped_macro_mae_uncapped"]
        )

        print(
            f"{row['model_name']:<22} "
            f"Capped={row['clipped_macro_mae_capped']:.4f} | "
            f"Uncapped={row['clipped_macro_mae_uncapped']:.4f} | "
            f"Improvement={improvement:+.4f}"
        )

print("\n=== RAW VS CLIPPED PERFORMANCE ===")

for _, row in successful.iterrows():
    clipping_effect = (
        row["clipped_macro_mae"]
        - row["raw_macro_mae"]
    )

    print(
        f"{row['dataset']} | {row['model_name']:<22} | "
        f"{row['strategy']:<8} | "
        f"Clipping MAE penalty={clipping_effect:+.4f}"
    )
