"""Values and exceptions as JSON types."""
import collections.abc
import dataclasses
import enum
import re


def plain(value):
    """*value* as JSON types; a dataclass field that holds its default is left out."""
    if isinstance(value, enum.Enum):
        return value.value
    if dataclasses.is_dataclass(value):
        out = {}
        for field in dataclasses.fields(value):
            item = getattr(value, field.name)
            default = (field.default_factory() if field.default_factory is not dataclasses.MISSING
                       else field.default)
            if default is dataclasses.MISSING or item != default:
                out[field.name] = plain(item)
        return out
    if isinstance(value, collections.abc.Mapping):
        return {str(plain(key)): plain(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted(map(plain, value))
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def call(function, *args, **kwargs):
    """The result of *function*, or the exception it raises, as JSON types."""
    try:
        return plain(function(*args, **kwargs))
    except Exception as e:  # noqa: BLE001 - the error is the recorded result
        return {"error": type(e).__name__, "message": re.sub(r"0x[0-9a-f]+", "0x", str(e))}
