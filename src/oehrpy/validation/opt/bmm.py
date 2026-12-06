"""openEHR Reference Model queries backed by the official BMM files.

The Basic Meta-Model (BMM) files are the machine-readable definition of the
openEHR RM from ``openEHR/specifications-ITS-BMM`` (vendored in ``bmm/``, see
the README there). They give, for every class, its ancestors and its
properties with their types, which is what a template check needs to answer:

* does this RM type have this attribute (own or inherited)?
* is a child of this type allowed under that attribute?
* is the attribute single- or multi-valued, and is it mandatory?

Only the data needed for those questions is read. Generic types are reduced
to their root type (``DV_INTERVAL<DV_QUANTITY>`` -> ``DV_INTERVAL``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

BMM_DIR = Path(__file__).parent / "bmm"
RM_FILE = "openehr_rm_1.1.0.bmm.json"
BASE_FILE = "openehr_base_1.2.0.bmm.json"


# ``Interval`` (the parent of ``DV_INTERVAL``) lives in BASE 1.1.0, which RM 1.1.0 does not
# include, so its properties are not in the vendored files.
_SUPPLEMENTARY_PROPERTIES: dict[str, tuple[str, ...]] = {
    "Interval": (
        "lower",
        "upper",
        "lower_unbounded",
        "upper_unbounded",
        "lower_included",
        "upper_included",
    ),
}


@dataclass(frozen=True)
class RmProperty:
    """One property of an RM class.

    ``type`` is the element type for containers and the root type for generics.
    It is ``None`` when the type is an open generic parameter (``EVENT.data: T``).
    """

    name: str
    type: str | None
    is_container: bool
    is_mandatory: bool


class RmModel:
    """Class hierarchy and properties of the openEHR RM."""

    def __init__(self, class_definitions: dict[str, dict[str, object]]) -> None:
        self._classes = class_definitions
        self._ancestors: dict[str, frozenset[str]] = {}
        self._properties: dict[str, dict[str, RmProperty]] = {}

    def has_class(self, name: str) -> bool:
        return name in self._classes

    def ancestors(self, name: str) -> frozenset[str]:
        """All transitive ancestors of ``name`` (not including itself)."""
        cached = self._ancestors.get(name)
        if cached is not None:
            return cached
        result: set[str] = set()
        stack = list(self._direct_ancestors(name))
        while stack:
            current = stack.pop()
            if current in result:
                continue
            result.add(current)
            stack.extend(self._direct_ancestors(current))
        frozen = frozenset(result)
        self._ancestors[name] = frozen
        return frozen

    def _direct_ancestors(self, name: str) -> list[str]:
        cls = self._classes.get(name)
        if cls is None:
            return []
        ancestors = cls.get("ancestors", [])
        return [a for a in ancestors if isinstance(a, str)] if isinstance(ancestors, list) else []

    def conforms_to(self, child: str, parent: str) -> bool:
        """True if ``child`` is ``parent`` or one of its descendants."""
        return child == parent or parent in self.ancestors(child)

    def properties(self, name: str) -> dict[str, RmProperty]:
        """Own and inherited properties of ``name``, keyed by property name."""
        cached = self._properties.get(name)
        if cached is not None:
            return cached
        result: dict[str, RmProperty] = {}
        for cls_name in (*sorted(self.ancestors(name)), name):
            for prop_name in _SUPPLEMENTARY_PROPERTIES.get(cls_name, ()):
                result[prop_name] = RmProperty(prop_name, None, False, False)
            cls = self._classes.get(cls_name)
            if cls is None:
                continue
            raw = cls.get("properties")
            if isinstance(raw, dict):
                for prop_name, prop in raw.items():
                    parsed = _parse_property(prop_name, prop)
                    if parsed is not None:
                        result[prop_name] = parsed
            # Templates also constrain argument-less functions as if they were
            # attributes (``DV_PROPORTION.is_integral``, ``EVENT.offset``).
            functions = cls.get("functions")
            if isinstance(functions, dict):
                for func_name, func in functions.items():
                    if isinstance(func, dict) and not func.get("parameters"):
                        result.setdefault(func_name, RmProperty(func_name, None, False, False))
        self._properties[name] = result
        return result


def _parse_property(name: str, prop: object) -> RmProperty | None:
    if not isinstance(prop, dict):
        return None
    kind = prop.get("_type")
    mandatory = bool(prop.get("is_mandatory", False))
    if kind == "P_BMM_SINGLE_PROPERTY":
        type_name = prop.get("type")
        return RmProperty(name, type_name if isinstance(type_name, str) else None, False, mandatory)
    if kind in ("P_BMM_CONTAINER_PROPERTY", "P_BMM_GENERIC_PROPERTY"):
        type_def = prop.get("type_def")
        if not isinstance(type_def, dict):
            return RmProperty(name, None, kind == "P_BMM_CONTAINER_PROPERTY", mandatory)
        key = "type" if kind == "P_BMM_CONTAINER_PROPERTY" else "root_type"
        type_name = type_def.get(key)
        return RmProperty(
            name,
            type_name if isinstance(type_name, str) else None,
            kind == "P_BMM_CONTAINER_PROPERTY",
            mandatory,
        )
    # P_BMM_SINGLE_PROPERTY_OPEN: the type is a generic parameter of the class
    return RmProperty(name, None, False, mandatory)


@lru_cache(maxsize=1)
def load_rm_model() -> RmModel:
    """Load the RM 1.1.0 model (with its BASE dependency) once."""
    classes: dict[str, dict[str, object]] = {}
    for file_name in (BASE_FILE, RM_FILE):
        with (BMM_DIR / file_name).open(encoding="utf-8") as f:
            data = json.load(f)
        classes.update(data.get("class_definitions", {}))
    return RmModel(classes)


def base_type(rm_type_name: str) -> str:
    """Reduce ``DV_INTERVAL<DV_QUANTITY>`` to ``DV_INTERVAL``."""
    return rm_type_name.partition("<")[0].strip()
