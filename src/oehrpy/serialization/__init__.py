"""
Serialization utilities for openEHR Reference Model objects.

This module provides functions for serializing and deserializing
openEHR RM objects to/from various formats:

- Canonical JSON: Standard openEHR JSON with _type discriminator
- FLAT format: Simplified format used by EHRBase (and back to canonical via
  :func:`flat_to_canonical`)
- STRUCTURED format: Nested (all-arrays) variant of FLAT, see :mod:`.structured`
"""

from .canonical import (
    from_canonical,
    get_type_registry,
    register_type,
    to_canonical,
)
from .flat import (
    FlatBuilder,
    FlatContext,
    FlatPath,
    FlatStyle,
    flatten_dict,
    unflatten_dict,
)
from .flat_to_canonical import FlatToCanonicalResult, flat_to_canonical
from .structured import from_structured, to_structured

__all__ = [
    # Canonical JSON
    "from_canonical",
    "to_canonical",
    "register_type",
    "get_type_registry",
    # FLAT format
    "FlatBuilder",
    "FlatContext",
    "FlatPath",
    "flatten_dict",
    "unflatten_dict",
    "FlatStyle",
    "FlatToCanonicalResult",
    "flat_to_canonical",
    # STRUCTURED format
    "to_structured",
    "from_structured",
]
