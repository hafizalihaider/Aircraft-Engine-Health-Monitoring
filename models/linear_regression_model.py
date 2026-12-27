from sklearn.linear_model import LinearRegression
from models.base_model import BaseModel


class LinearRegressionModel(BaseModel):
    MODEL_NAME = "Linear Regression"

    def build_estimator(self):
        return LinearRegression()
