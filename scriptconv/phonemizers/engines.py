"""The import of the optional engine of a backend."""
import importlib
from typing import Optional


def require_engine(module: str, label: str, extra: str, package: Optional[str] = None):
    """The imported *module* of an optional engine.

    Raises:
        ImportError: If it is missing; the message names *package*, the
            top-level package of *module* by default, for the *label*
            phonemizer, and the *extra* that installs it.
    """
    try:
        return importlib.import_module(module)
    except ImportError as e:
        package = package or module.split(".")[0]
        raise ImportError(
            f"{package} is required for the {label} phonemizer. "
            f"Install it with 'pip install {package}' "
            f"(or 'pip install scriptconv[{extra}]')."
        ) from e
