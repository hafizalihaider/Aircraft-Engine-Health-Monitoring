
import re

import numpy as np


class RULPredictor:
    """
    Model-independent wrapper for RUL regression models.

    Stores model identity inside the serialized predictor so that
    downstream application components do not need hardcoded
    algorithm-name mappings.
    """

    def __init__(self, model):
        if not callable(getattr(model, "fit", None)) or not callable(
            getattr(model, "predict", None)
        ):
            raise TypeError(
                "Model must provide callable fit() and predict() methods"
            )

        self._model = model
        self._is_trained = False
        self._feature_count = None
        self._feature_names = None

        # Persisted model identity.
        self._model_name = None
        self._model_slug = None

    @property
    def model(self):
        return self._model

    @property
    def feature_names(self):
        return (
            list(self._feature_names)
            if self._feature_names is not None
            else None
        )

    @property
    def model_name(self):
        return self._model_name

    @property
    def model_slug(self):
        return self._model_slug

    def set_model_identity(self, model_name):
        """
        Attach the registered model name to this predictor.

        The display name comes from the training registry.
        The slug is generated automatically.
        """

        if not isinstance(model_name, str):
            raise TypeError(
                "Model name must be a string."
            )

        model_name = model_name.strip()

        if not model_name:
            raise ValueError(
                "Model name cannot be empty."
            )

        slug = re.sub(
            r"[^a-z0-9]+",
            "_",
            model_name.lower(),
        ).strip("_")

        if not slug:
            raise ValueError(
                f"Could not generate a model slug from: {model_name}"
            )

        self._model_name = model_name
        self._model_slug = slug

    def get_model_identity(self):
        """
        Return the persisted model identity.

        Returns None for legacy artifacts that predate model metadata.
        """

        if not self._model_name or not self._model_slug:
            return None

        return {
            "name": self._model_name,
            "slug": self._model_slug,
        }

    def train(self, X_train, y_train):
        if X_train is None or y_train is None:
            raise ValueError(
                "Training data cannot be None"
            )

        X_array = np.asarray(
            X_train,
            dtype=float,
        )

        y_array = np.asarray(
            y_train,
            dtype=float,
        ).reshape(-1)

        if (
            X_array.ndim != 2
            or X_array.shape[0] == 0
            or X_array.shape[1] == 0
        ):
            raise ValueError(
                "Training features must be a non-empty 2D array"
            )

        if len(X_array) != len(y_array):
            raise ValueError(
                "Training features and targets have different lengths"
            )

        if (
            not np.isfinite(X_array).all()
            or not np.isfinite(y_array).all()
        ):
            raise ValueError(
                "Training data contains non-finite values"
            )

        feature_names = (
            list(X_train.columns)
            if hasattr(X_train, "columns")
            else None
        )

        if feature_names is not None:
            if (
                len(feature_names) != X_array.shape[1]
                or not all(
                    isinstance(name, str)
                    for name in feature_names
                )
            ):
                raise ValueError(
                    "Invalid training feature names"
                )

        try:
            self._model.fit(
                X_train,
                y_array,
            )
        except Exception:
            self._is_trained = False
            self._feature_count = None
            self._feature_names = None
            raise

        self._feature_count = X_array.shape[1]
        self._feature_names = feature_names
        self._is_trained = True

    def predict(self, X):
        if not self._is_trained:
            raise RuntimeError(
                "Model must be trained before prediction"
            )

        if X is None:
            raise ValueError(
                "Prediction input cannot be None"
            )

        X_array = np.asarray(
            X,
            dtype=float,
        )

        if (
            X_array.ndim != 2
            or X_array.shape[0] == 0
            or X_array.shape[1] == 0
        ):
            raise ValueError(
                "Prediction input must be a non-empty 2D array"
            )

        if X_array.shape[1] != self._feature_count:
            raise ValueError(
                f"Expected {self._feature_count} features, "
                f"received {X_array.shape[1]}"
            )

        if self._feature_names is not None:
            if (
                not hasattr(X, "columns")
                or list(X.columns) != self._feature_names
            ):
                raise ValueError(
                    "Prediction feature names or order do not match training"
                )

        if not np.isfinite(X_array).all():
            raise ValueError(
                "Prediction input contains non-finite values"
            )

        predictions = np.asarray(
            self._model.predict(X),
            dtype=float,
        )

        if predictions.ndim == 2 and predictions.shape[1] == 1:
            predictions = predictions.reshape(-1)
        elif predictions.ndim != 1:
            raise ValueError(
                "Model generated invalid predictions"
            )

        if (
            len(predictions) != X_array.shape[0]
            or not np.isfinite(predictions).all()
        ):
            raise ValueError(
                "Model generated invalid predictions"
            )

        return predictions
