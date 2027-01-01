"""The public API: the names of each ``__all__`` and the shape of each function and class among them.

The expected values are in ``tests/public_api_pins.py``.

- A function and a class pin ``inspect.signature`` as text.
- An enum pins its members and a dataclass its fields with their defaults.
- An exception pins the signature of its own constructor, if it has one.
- An enum and an exception pin their base classes.
- A class that is not an enum or an exception pins each public method and property that it or a scriptconv
  base of it defines: the signature without annotations, or ``property``.
- The same classes pin, by name only, their public class attributes and the public instance attributes
  that an ``__init__`` sets.
- Any other object (a registry, a constant, a type alias) pins ``None``: its name only.
"""
import ast
import dataclasses
import enum
import functools
import importlib
import inspect
import textwrap

import pytest

from tests.public_api_pins import ATTRIBUTES, BASES, INSTANCE_ATTRIBUTES, METHODS, PUBLIC_API, UNANNOTATED

METHOD_WRAPPERS = (classmethod, staticmethod, property, functools.cached_property)


def pinned_classes():
    """The pinned classes, by name, each from the first module that exports it."""
    found = {}
    for module, names in PUBLIC_API.items():
        for name in names:
            obj = getattr(importlib.import_module(module), name)
            if inspect.isclass(obj):
                found.setdefault(name, obj)
    return found


CLASSES = pinned_classes()
WITH_BASES = {name: cls for name, cls in CLASSES.items() if issubclass(cls, (enum.Enum, BaseException))}
WITH_METHODS = {name: cls for name, cls in CLASSES.items() if name not in WITH_BASES}


def describe(name, obj):
    if not (inspect.isclass(obj) or inspect.isfunction(obj)):
        return None
    if inspect.isclass(obj) and issubclass(obj, enum.Enum):
        return sorted((member.name, member.value) for member in obj.__members__.values())
    if dataclasses.is_dataclass(obj):
        return [(f.name, _default(f)) for f in dataclasses.fields(obj)]
    if inspect.isclass(obj) and issubclass(obj, BaseException) and "__init__" not in vars(obj):
        return None
    signature = inspect.signature(obj)
    if name in UNANNOTATED:
        signature = _unannotated(signature)
    return str(signature)


def scriptconv_classes(cls):
    """``cls`` and its bases that scriptconv defines, in resolution order."""
    return [klass for klass in cls.__mro__ if klass.__module__.split(".")[0] == "scriptconv"]


def _is_method(raw):
    return inspect.isfunction(raw) or isinstance(raw, METHOD_WRAPPERS)


def public_members(cls):
    """The public methods and properties of ``cls`` and of its bases in scriptconv."""
    found = {}
    for klass in scriptconv_classes(cls):
        for name, raw in vars(klass).items():
            if not name.startswith("_") and _is_method(raw):
                found.setdefault(name, raw)
    return found


def public_attributes(cls):
    """The public class attributes, the annotated ones without a value included. A dataclass field is not
    one: the field pin holds it."""
    found = set()
    for klass in scriptconv_classes(cls):
        found.update(name for name, raw in vars(klass).items() if not _is_method(raw))
        found.update(inspect.get_annotations(klass))
    if dataclasses.is_dataclass(cls):
        found -= {field.name for field in dataclasses.fields(cls)}
    return sorted(name for name in found if not name.startswith("_"))


def instance_attributes(cls):
    """The public names that an ``__init__`` in scriptconv assigns on ``self``, read from the source."""
    found = set()
    for klass in scriptconv_classes(cls):
        body = ast.parse(textwrap.dedent(inspect.getsource(klass))).body[0].body
        for init in (node for node in body if isinstance(node, ast.FunctionDef) and node.name == "__init__"):
            found.update(node.attr for node in ast.walk(init)
                         if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
                         and isinstance(node.value, ast.Name) and node.value.id == "self")
    return sorted(name for name in found if not name.startswith("_"))


def describe_member(cls, name):
    if isinstance(public_members(cls)[name], (property, functools.cached_property)):
        return "property"
    return str(_unannotated(inspect.signature(getattr(cls, name))))


def _unannotated(signature):
    return signature.replace(
        parameters=[p.replace(annotation=p.empty) for p in signature.parameters.values()],
        return_annotation=signature.empty)


def _default(field):
    if field.default_factory is not dataclasses.MISSING:
        return "factory " + field.default_factory.__name__
    if field.default is dataclasses.MISSING:
        return "required"
    return repr(field.default)


@pytest.mark.parametrize("module", sorted(PUBLIC_API))
def test_the_pinned_names_are_the_public_names(module):
    assert sorted(importlib.import_module(module).__all__) == sorted(PUBLIC_API[module])


@pytest.mark.parametrize("module, name",
                         [pytest.param(module, name, id=f"{module}.{name}")
                          for module, names in PUBLIC_API.items() for name in names])
def test_a_public_name_keeps_its_shape(module, name):
    obj = getattr(importlib.import_module(module), name)
    assert describe(name, obj) == PUBLIC_API[module][name]


def test_each_enum_and_exception_has_its_bases_pinned():
    assert sorted(WITH_BASES) == sorted(BASES)


@pytest.mark.parametrize("name", sorted(BASES))
def test_an_enum_or_exception_keeps_its_bases(name):
    assert ", ".join(base.__name__ for base in CLASSES[name].__bases__) == BASES[name]


@pytest.mark.parametrize("name", sorted(WITH_METHODS))
def test_the_pinned_members_are_the_public_members(name):
    assert sorted(public_members(WITH_METHODS[name])) == sorted(METHODS.get(name, {}))


@pytest.mark.parametrize("name, member",
                         [pytest.param(name, member, id=f"{name}.{member}")
                          for name, members in METHODS.items() for member in members])
def test_a_public_member_keeps_its_shape(name, member):
    assert describe_member(CLASSES[name], member) == METHODS[name][member]


@pytest.mark.parametrize("name", sorted(WITH_METHODS))
def test_the_class_attributes_are_the_pinned_ones(name):
    assert public_attributes(WITH_METHODS[name]) == ATTRIBUTES.get(name, [])


@pytest.mark.parametrize("name", sorted(WITH_METHODS))
def test_the_instance_attributes_are_the_pinned_ones(name):
    assert instance_attributes(WITH_METHODS[name]) == INSTANCE_ATTRIBUTES.get(name, [])
