from abc import ABC, abstractmethod
from typing import Any


class BaseModel(ABC):
    MODEL_NAME: str

    @abstractmethod
    def build_estimator(self) -> Any:
        """Return a fresh, unfitted regression estimator."""
        raise NotImplementedError
