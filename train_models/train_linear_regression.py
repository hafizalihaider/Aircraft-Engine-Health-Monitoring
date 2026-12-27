"""Train Linear Regression models for all C-MAPSS subsets."""

import joblib

from src.models import create_model
from src.rul_predictor import RULPredictor
from train_models.common import (
    MODEL_DIR,
    SUBSETS,
    load_dataset,
    prepare_data,
    evaluate_model,
    evaluate_test_set,
)


def train_linear_regression():
    family = "linear_regression"
    output_dir = MODEL_DIR / family
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\nLINEAR REGRESSION TRAINING")
    print("=" * 55)

    for fd in SUBSETS:
        print(f"\n{fd}")
        train_df, test_df, test_rul = load_dataset(fd)

        X_train, X_val, y_train, y_val = prepare_data(train_df)

        validation_model = RULPredictor(create_model(family))
        validation_model.train(X_train, y_train)

        validation_scores = evaluate_model(
            validation_model, X_val, y_val
        )

        print(
            f"Validation | MAE: {validation_scores['mae']:.4f} "
            f"| RMSE: {validation_scores['rmse']:.4f}"
        )

        final_model = RULPredictor(create_model(family))
        final_model.train(
            train_df.drop(columns=["unit_id", "RUL"])[
                validation_model.feature_names
            ],
            train_df["RUL"],
        )

        artifact = output_dir / f"{fd}_capped125_{family}.joblib"
        joblib.dump(final_model, artifact)

        test_scores = evaluate_test_set(final_model, test_df, test_rul)

        print(f"Saved: {artifact}")
        print(
            f"NASA Test | MAE: {test_scores['mae']:.4f} "
            f"| RMSE: {test_scores['rmse']:.4f}"
        )


if __name__ == "__main__":
    train_linear_regression()