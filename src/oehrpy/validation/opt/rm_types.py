"""Known RM type registry for OPT validation.

Dynamically imports the RM type set from oehrpy.rm to stay in sync.
"""

from __future__ import annotations

import inspect


def get_known_rm_types() -> frozenset[str]:
    """Return the set of all known openEHR RM 1.1.0 type names.

    Imports from the generated RM module to stay in sync automatically.
    """
    from pydantic import BaseModel

    import oehrpy.rm.rm_types as rm_module

    return frozenset(
        name
        for name in dir(rm_module)
        if not name.startswith("_")
        and name[0].isupper()
        and inspect.isclass(getattr(rm_module, name))
        and issubclass(getattr(rm_module, name), BaseModel)
        and name not in ("BaseModel",)
    )


# Cache the set at module level for performance
KNOWN_RM_TYPES: frozenset[str] = get_known_rm_types()

# Abstract classes of RM 1.1.0 (``is_abstract`` in the official BMM, specifications-ITS-BMM
# ``openehr_rm_1.1.0.bmm.json``). The RM classes above are generated from the JSON Schema, which
# only contains instantiable classes, so these are missing from KNOWN_RM_TYPES. Archetypes and
# templates may still constrain an abstract class, e.g. ``EVENT[at0002]`` for the ``any_event``
# node, and EHRBase accepts it.
ABSTRACT_RM_TYPES: frozenset[str] = frozenset(
    {
        "ACCESS_CONTROL_SETTINGS",
        "ACTOR",
        "AUTHORED_RESOURCE",
        "CARE_ENTRY",
        "CONTENT_ITEM",
        "DATA_STRUCTURE",
        "DATA_VALUE",
        "DV_ABSOLUTE_QUANTITY",
        "DV_AMOUNT",
        "DV_ENCAPSULATED",
        "DV_ORDERED",
        "DV_QUANTIFIED",
        "DV_TEMPORAL",
        "DV_TIME_SPECIFICATION",
        "ENTRY",
        "EVENT",
        "EXTERNAL_ENVIRONMENT_ACCESS",
        "EXTRACT_CONTENT_ITEM",
        "EXTRACT_ITEM",
        "ITEM",
        "ITEM_STRUCTURE",
        "LOCATABLE",
        "MESSAGE_CONTENT",
        "PARTY",
        "PARTY_PROXY",
        "PATHABLE",
        "RESOURCE_USE",
        "VERSION",
        "VIEW_ENTRY",
        "VIEW_ITEM",
    }
)

# Primitive types that appear as rm_type_name of C_PRIMITIVE_OBJECT nodes in
# OPT 1.4 (e.g. DV_BOOLEAN.value -> BOOLEAN). They are not generated as RM
# classes but are valid in templates.
PRIMITIVE_RM_TYPES: frozenset[str] = frozenset(
    {
        "BOOLEAN",
        "INTEGER",
        "INTEGER64",
        "REAL",
        "DOUBLE",
        "STRING",
        "CHARACTER",
        "OCTET",
        "URI",
        "ISO8601_DATE",
        "ISO8601_TIME",
        "ISO8601_DATE_TIME",
        "ISO8601_DURATION",
        "DATE",
        "TIME",
        "DATE_TIME",
        "DURATION",
    }
)


# DV_ORDERED and its descendants in RM 1.1.0. The generated RM classes do not
# model inheritance, so the hierarchy is listed explicitly.
DV_ORDERED_TYPES: frozenset[str] = frozenset(
    {
        "DV_ORDERED",
        "DV_ORDINAL",
        "DV_SCALE",
        "DV_QUANTIFIED",
        "DV_AMOUNT",
        "DV_ABSOLUTE_QUANTITY",
        "DV_QUANTITY",
        "DV_COUNT",
        "DV_PROPORTION",
        "DV_TEMPORAL",
        "DV_DATE",
        "DV_TIME",
        "DV_DATE_TIME",
        "DV_DURATION",
    }
)

# Generic RM types that appear in OPTs, mapped to the allowed types of each
# generic parameter (RM 1.1.0: DV_INTERVAL<T: DV_ORDERED>,
# REFERENCE_RANGE<T: DV_ORDERED>).
GENERIC_RM_TYPES: dict[str, tuple[frozenset[str], ...]] = {
    "DV_INTERVAL": (DV_ORDERED_TYPES,),
    "REFERENCE_RANGE": (DV_ORDERED_TYPES,),
}


def is_known_rm_type(rm_type: str) -> bool:
    """Return True if ``rm_type`` is a valid rm_type_name in an OPT.

    Accepts RM classes, abstract RM classes, primitive types and generic types such as
    ``DV_INTERVAL<DV_QUANTITY>``. A generic type must have a known generic
    base, the declared number of parameters, and parameters that satisfy the
    base's constraints. Parsing is a single non-recursive step, so nested or
    malformed generics are rejected rather than recursed into.
    """
    rm_type = rm_type.strip()
    if rm_type in KNOWN_RM_TYPES or rm_type in ABSTRACT_RM_TYPES or rm_type in PRIMITIVE_RM_TYPES:
        return True
    if not rm_type.endswith(">") or "<" not in rm_type:
        return False

    base, _, params = rm_type[:-1].partition("<")
    constraints = GENERIC_RM_TYPES.get(base.strip())
    if constraints is None or "<" in params or ">" in params:
        return False
    parts = [p.strip() for p in params.split(",")]
    if len(parts) != len(constraints):
        return False
    return all(part in allowed for part, allowed in zip(parts, constraints, strict=True))


# Candidates for "did you mean": every class a template may name
_SUGGESTION_TYPES: frozenset[str] = KNOWN_RM_TYPES | ABSTRACT_RM_TYPES


def suggest_rm_type(invalid_type: str) -> str | None:
    """Suggest a correct RM type name for a misspelled one.

    Uses substring matching and word-part overlap to find close matches.
    """
    invalid_upper = invalid_type.upper()

    # Exact case-insensitive match
    for known in _SUGGESTION_TYPES:
        if known.upper() == invalid_upper:
            return known

    # Split into parts by underscore and find best overlap
    invalid_parts = set(invalid_upper.split("_"))
    best_score = 0
    best_match: str | None = None

    for known in _SUGGESTION_TYPES:
        known_parts = set(known.upper().split("_"))
        # Count shared word parts
        shared = len(invalid_parts & known_parts)
        if shared > best_score:
            best_score = shared
            best_match = known
        elif shared == best_score and best_match is not None:
            # Prefer the shorter name (more likely the intended type)
            if len(known) < len(best_match):
                best_match = known

    # Also check substring containment
    for known in _SUGGESTION_TYPES:
        if (known.upper() in invalid_upper or invalid_upper in known.upper()) and best_score < 2:
            return known

    if best_score >= 2:
        return best_match

    return None
