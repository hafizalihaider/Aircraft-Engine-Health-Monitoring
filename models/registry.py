import importlib
import inspect
import pkgutil
from pathlib import Path

from models.base_model import BaseModel


def discover_models():
    discovered = {}
    package_path = Path(__file__).resolve().parent

    for item in pkgutil.iter_modules([str(package_path)]):
        if not item.name.endswith("_model"):
            continue

        module = importlib.import_module(f"models.{item.name}")

        for _, cls in inspect.getmembers(module, inspect.isclass):
            if (
                cls is BaseModel
                or not issubclass(cls, BaseModel)
                or cls.__module__ != module.__name__
                or inspect.isabstract(cls)
            ):
                continue

            instance = cls()
            name = instance.MODEL_NAME

            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Invalid model name: {cls.__name__}")

            if name in discovered:
                raise ValueError(f"Duplicate model name: {name}")

            discovered[name] = instance

    if not discovered:
        raise RuntimeError("No compatible models discovered.")

    return discovered
