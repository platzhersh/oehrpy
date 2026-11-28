"""STRUCTURED (structSDT) format conversion.

STRUCTURED is the nested form of FLAT: every node is an array (even single
items), array position replaces the ``:N`` index, and data type attributes
keep their ``|`` prefix as keys. Converting is a mechanical rewrite that needs
no template and no CDR call.

FLAT::

    {
        "ctx/language": "en",
        "vital_signs/body_temperature:0/any_event:0/temperature|magnitude": 37.2,
        "vital_signs/body_temperature:0/any_event:0/temperature|unit": "°C",
    }

STRUCTURED::

    {
        "ctx": {"language": "en"},
        "vital_signs": [{
            "body_temperature": [{
                "any_event": [{
                    "temperature": [{"|magnitude": 37.2, "|unit": "°C"}]
                }]
            }]
        }]
    }

Conventions:

- ``ctx/...`` keys become a plain object under ``"ctx"`` (not arrays); the
  rest of the key, including any ``|attribute``, is kept as the object key.
- A leaf without attributes is the bare value: ``{"time": ["2020-01-01"]}``.
- A node with both its own value and children/attributes stores the value
  under the empty key ``""``.
- An explicit ``None`` value is stored as ``{"": None}`` so it is not mistaken
  for index padding.
- Gaps in indexes (``a:0``, ``a:2``) are filled with ``None`` and skipped
  again by :func:`from_structured`, which keeps the original positions.
"""

from __future__ import annotations

import re
from typing import Any

from .flat import FlatStyle

_INDEX_RE = re.compile(r"^(.+):(\d+)$")
_CTX = "ctx"
_VALUE_KEY = ""


def to_structured(flat: dict[str, Any]) -> dict[str, Any]:
    """Convert a FLAT composition to STRUCTURED.

    Works for both FLAT styles: a segment without index is position 0.

    Raises:
        ValueError: If two keys address the same slot (e.g. ``a`` and ``a:0``
            with different values) or a node is used as value and container
            in conflicting ways.
    """
    result: dict[str, Any] = {}
    for key, value in flat.items():
        if key.startswith(f"{_CTX}/"):
            ctx = result.setdefault(_CTX, {})
            ctx_key = key[len(_CTX) + 1 :]
            if ctx_key in ctx:
                raise ValueError(f"Duplicate FLAT key: {key!r}")
            ctx[ctx_key] = value
            continue

        path, sep, attribute = key.partition("|")
        node: dict[str, Any] = result
        segments = path.split("/")
        for i, segment in enumerate(segments):
            match = _INDEX_RE.match(segment)
            name, index = (match.group(1), int(match.group(2))) if match else (segment, 0)
            items = node.setdefault(name, [])
            if not isinstance(items, list):
                raise ValueError(f"Conflicting FLAT key: {key!r}")
            items.extend([None] * (index + 1 - len(items)))
            if i == len(segments) - 1:
                _set_leaf(items, index, attribute if sep else None, value, key)
            else:
                element = items[index]
                if element is None or not isinstance(element, dict):
                    # Promote a bare value to the "" slot of a container.
                    element = {} if element is None else {_VALUE_KEY: element}
                    items[index] = element
                node = element
    return result


def _set_leaf(items: list[Any], index: int, attribute: str | None, value: Any, key: str) -> None:
    current = items[index]
    if attribute is None:
        if current is None:
            # A supplied None must not look like sparse-index padding.
            items[index] = value if value is not None else {_VALUE_KEY: None}
        elif isinstance(current, dict) and _VALUE_KEY not in current:
            current[_VALUE_KEY] = value
        else:
            raise ValueError(f"Duplicate FLAT key: {key!r}")
        return
    if current is None or not isinstance(current, dict):
        current = {} if current is None else {_VALUE_KEY: current}
        items[index] = current
    attr_key = f"|{attribute}"
    if attr_key in current:
        raise ValueError(f"Duplicate FLAT key: {key!r}")
    current[attr_key] = value


def from_structured(
    structured: dict[str, Any],
    flat_style: FlatStyle = "unindexed",
) -> dict[str, Any]:
    """Convert a STRUCTURED composition to FLAT.

    Args:
        structured: The STRUCTURED composition.
        flat_style: ``"indexed"`` (Better) writes ``:N`` on every node that
            has child nodes, and on leaves only when they repeat;
            ``"unindexed"`` (default, EHRBase 2.x) leaves out ``:0`` whenever
            a node has a single item. No template is consulted, so the
            output is an index-complete form, not template-verified.

    Raises:
        ValueError: If a node is not an array.
    """
    flat: dict[str, Any] = {}
    for name, items in structured.items():
        if name == _CTX and isinstance(items, dict):
            for ctx_key, value in items.items():
                flat[f"{_CTX}/{ctx_key}"] = value
            continue
        _walk(name, items, "", flat, flat_style)
    return flat


def _walk(name: str, items: Any, prefix: str, flat: dict[str, Any], style: FlatStyle) -> None:
    path = f"{prefix}/{name}" if prefix else name
    if not isinstance(items, list):
        raise ValueError(f"STRUCTURED node {path!r} must be an array, got {type(items).__name__}")
    present = [i for i, item in enumerate(items) if item is not None]
    single = len(present) == 1 and present[0] == 0
    for index in present:
        element = items[index]
        # Indexed style (Better) indexes container nodes; a lone leaf
        # (``temperature|magnitude``) stays unindexed.
        omit_index = single and (style == "unindexed" or not _has_children(element))
        node_path = path if omit_index else f"{path}:{index}"
        if not isinstance(element, dict):
            flat[node_path] = element
            continue
        for key, value in element.items():
            if key == _VALUE_KEY:
                flat[node_path] = value
            elif key.startswith("|"):
                flat[f"{node_path}{key}"] = value
            else:
                _walk(key, value, node_path, flat, style)


def _has_children(element: Any) -> bool:
    return isinstance(element, dict) and any(
        key != _VALUE_KEY and not key.startswith("|") for key in element
    )
