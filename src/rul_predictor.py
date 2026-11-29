from sklearn.base import RegressorMixin

class RULPredictor:
    def __init__(self, model):
        if not isinstance(model, RegressorMixin):
            raise TypeError("RULPredictor requires a scikit-learn regression model")
        self._model = model

    @property
    def model(self):
        if "_model" in self.__dict__:
            return self._model
        return self.__dict__["model"]

    def train(self, X_train, y_train):
        self.model.fit(X_train, y_train)

    def predict(self, X):
        return self.model.predict(X)