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


def is_known_rm_type(rm_type: str) -> bool:
    """Return True if ``rm_type`` is a valid rm_type_name in an OPT.

    Accepts RM classes, primitive types and generic types such as
    ``DV_INTERVAL<DV_QUANTITY>``, whose base and parameters must be known.
    """
    rm_type = rm_type.strip()
    if rm_type in KNOWN_RM_TYPES or rm_type in PRIMITIVE_RM_TYPES:
        return True
    if rm_type.endswith(">") and "<" in rm_type:
        base, _, params = rm_type[:-1].partition("<")
        parts = [p.strip() for p in params.split(",")]
        return (
            is_known_rm_type(base) and bool(parts) and all(p and is_known_rm_type(p) for p in parts)
        )
    return False


def suggest_rm_type(invalid_type: str) -> str | None:
    """Suggest a correct RM type name for a misspelled one.

    Uses substring matching and word-part overlap to find close matches.
    """
    invalid_upper = invalid_type.upper()

    # Exact case-insensitive match
    for known in KNOWN_RM_TYPES:
        if known.upper() == invalid_upper:
            return known

    # Split into parts by underscore and find best overlap
    invalid_parts = set(invalid_upper.split("_"))
    best_score = 0
    best_match: str | None = None

    for known in KNOWN_RM_TYPES:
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
    for known in KNOWN_RM_TYPES:
        if (known.upper() in invalid_upper or invalid_upper in known.upper()) and best_score < 2:
            return known

    if best_score >= 2:
        return best_match

    return None
