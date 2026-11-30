
from train_model import load_dataset, prepare_data, compare_models, subsets

print("C-MAPSS model comparison")
print("Selection criterion: lowest validation MAE; RMSE breaks ties")

for fd in subsets:
    print(f"\n{'=' * 45}\n{fd}\n{'=' * 45}")

    train_df, _, _ = load_dataset(fd)
    X_train, X_val, y_train, y_val = prepare_data(train_df)

    results, best_model_name = compare_models(X_train, X_val, y_train, y_val)

    print("\nValidation results:")
    for name, scores in results.items():
        print(f"{name}: MAE={scores['mae']:.2f}, RMSE={scores['rmse']:.2f}")

    print(f"\nBest validation model: {best_model_name}")
