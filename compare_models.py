from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from src.rul_predictor import RULPredictor
from train_model import load_dataset, prepare_data, evaluate_model, subsets

for fd in subsets:
    print(f"\nComparing models on {fd}...")

    train_df, test_df, test_rul = load_dataset(fd)
    X_train, X_val, y_train, y_val = prepare_data(train_df)

    models = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    }

    for name, model in models.items():
        predictor = RULPredictor(model)
        predictor.train(X_train, y_train)

        mae, rmse = evaluate_model(predictor, X_val, y_val)

        print(f"{name}: MAE = {mae:.2f}, RMSE = {rmse:.2f}")