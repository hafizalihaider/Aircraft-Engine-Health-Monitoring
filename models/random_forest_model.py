from sklearn.ensemble import RandomForestRegressor
from models.base_model import BaseModel


class RandomForestModel(BaseModel):
    MODEL_NAME = "Random Forest"

    def build_estimator(self):
        return RandomForestRegressor(
            n_estimators=100,
            random_state=42,
            n_jobs=-1
        )
