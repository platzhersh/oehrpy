"""FLAT path dialect conversion (EHRBase vs. Better).

EHRBase 2.x writes FLAT paths without ``:0`` indexes for single items, and
collapses a single event into its observation. Better uses the classic
Marand-style format where repeating nodes carry an index
(``vital_signs/body_temperature:0/any_event:0/temperature|magnitude``).

The right form of a path depends on the template, so conversion is driven by a
parsed Web Template (ADR-0005): a segment gets ``:0`` when its node can occur
more than once, and ``any_event`` is inserted when the Web Template has an
event node between a parent and the segment.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from oehrpy.validation.platforms import PlatformDialect, PlatformType, get_dialect

if TYPE_CHECKING:
    from oehrpy.validation.web_template import ParsedWebTemplate

_INDEX_RE = re.compile(r":\d+$")
_EVENT_RM_TYPES = frozenset({"EVENT", "POINT_EVENT", "INTERVAL_EVENT"})


def resolve_dialect(dialect: PlatformDialect | PlatformType | str) -> PlatformDialect:
    """Return a ``PlatformDialect`` from an instance or a platform name."""
    if isinstance(dialect, PlatformDialect):
        return dialect
    if dialect not in ("ehrbase", "better"):
        msg = f"Unknown platform dialect: {dialect!r} (expected 'ehrbase' or 'better')"
        raise ValueError(msg)
    return get_dialect(dialect)  # type: ignore[arg-type]


def _strip_index(segment: str) -> str:
    return _INDEX_RE.sub("", segment)


def apply_dialect(
    path: str,
    dialect: PlatformDialect | PlatformType | str,
    web_template: ParsedWebTemplate,
) -> str:
    """Rewrite one FLAT path for the given platform dialect.

    ``ctx/`` shorthand paths and paths that are not in the Web Template are
    returned unchanged. A ``|attribute`` suffix is preserved.

    Args:
        path: FLAT path in either style (existing indexes are ignored).
        dialect: Target dialect.
        web_template: Parsed Web Template of the target template.
    """
    target = resolve_dialect(dialect)
    if path.startswith("ctx/"):
        return path

    base, sep, suffix = path.partition("|")
    segments = [_strip_index(s) for s in base.split("/")]

    out: list[str] = []
    current = ""  # unindexed path of the node we are at
    for seg in segments:
        candidate = f"{current}/{seg}" if current else seg
        node = web_template.nodes.get(candidate)

        if node is None and target.includes_any_event and current:
            parent = web_template.nodes.get(current)
            if parent is not None:
                for child in parent.children:
                    if child.rm_type in _EVENT_RM_TYPES and f"{child.path}/{seg}" in (
                        web_template.nodes
                    ):
                        out.append(child.id + (":0" if target.uses_index_notation else ""))
                        current = child.path
                        candidate = f"{current}/{seg}"
                        node = web_template.nodes[candidate]
                        break

        if node is None:
            # Not a known node: leave the rest of the path as the caller wrote it.
            out.append(seg)
            current = candidate
            continue

        if target.uses_index_notation and node.is_multi_occurrence:
            out.append(f"{seg}:0")
        else:
            out.append(seg)
        current = candidate

    return "/".join(out) + (sep + suffix if sep else "")


def apply_dialect_to_flat(
    flat: dict[str, object],
    dialect: PlatformDialect | PlatformType | str,
    web_template: ParsedWebTemplate,
) -> dict[str, object]:
    """Rewrite all keys of a FLAT composition for the given platform dialect."""
    return {apply_dialect(k, dialect, web_template): v for k, v in flat.items()}
