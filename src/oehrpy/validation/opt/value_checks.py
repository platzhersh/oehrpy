"""Checks on the value constraints inside a template (C_STRING, C_DV_ORDINAL, ...).

These look at leaf constraints, not at structure:

* INVALID_RANGE: an interval whose lower bound is above its upper bound, or
  that is empty because both bounds are equal and one is excluded.
* DUPLICATE_ORDINAL: a ``C_DV_ORDINAL`` list that uses one symbol code for
  several entries. Repeated ordinal *values* are legal and common (eREACT
  templates score two answers alike), so they are not reported.
* DUPLICATE_QUANTITY_UNIT: a ``C_DV_QUANTITY`` list that repeats a unit.
* INVALID_STRING_PATTERN: a ``C_STRING`` pattern that is not a valid regular
  expression.

Occurrences intervals are covered by INVALID_OCCURRENCES and left out here.
"""

from __future__ import annotations

import re
from typing import Literal
from xml.etree.ElementTree import Element

from .issue_codes import (
    DUPLICATE_ORDINAL,
    DUPLICATE_QUANTITY_UNIT,
    INVALID_RANGE,
    INVALID_STRING_PATTERN,
)

IssueData = dict[str, str | None]

_XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
# Intervals checked elsewhere
_SKIPPED_INTERVALS = frozenset({"occurrences"})


def _local(el: Element) -> str:
    tag = el.tag if isinstance(el.tag, str) else ""
    return tag.split("}")[-1]


def _xsi(el: Element) -> str:
    return el.get(_XSI_TYPE, "").split(":")[-1]


def _text(el: Element, tag: str) -> str | None:
    for child in el:
        if _local(child) == tag:
            return (child.text or "").strip() or None
    return None


def _issue(
    code: str,
    message: str,
    suggestion: str,
    severity: Literal["error", "warning", "info"] = "warning",
    node_id: str | None = None,
    archetype_id: str | None = None,
) -> IssueData:
    return {
        "severity": severity,
        "category": "semantic",
        "code": code,
        "message": message,
        "xpath": None,
        "node_id": node_id,
        "archetype_id": archetype_id,
        "suggestion": suggestion,
    }


def _context(el: Element, parents: dict[Element, Element]) -> tuple[str | None, str | None]:
    """(node_id, archetype_id) of the nearest enclosing nodes."""
    node_id: str | None = None
    current: Element | None = el
    while current is not None:
        if node_id is None:
            node_id = _text(current, "node_id")
        archetype = next((c for c in current if _local(c) == "archetype_id"), None)
        if archetype is not None:
            return node_id, _text(archetype, "value")
        current = parents.get(current)
    return node_id, None


def _number(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _is_true(el: Element, tag: str, default: bool = True) -> bool:
    text = _text(el, tag)
    return default if text is None else text.lower() == "true"


def _empty_interval(el: Element) -> str | None:
    """Describe why a numeric interval can contain no value, or None."""
    if _is_true(el, "lower_unbounded", False) or _is_true(el, "upper_unbounded", False):
        return None
    lower, upper = _number(_text(el, "lower")), _number(_text(el, "upper"))
    if lower is None or upper is None:
        return None
    if lower > upper:
        return f"lower bound {_text(el, 'lower')} is above upper bound {_text(el, 'upper')}"
    if lower == upper and not (_is_true(el, "lower_included") and _is_true(el, "upper_included")):
        return f"both bounds are {_text(el, 'lower')} and one of them is excluded"
    return None


def _duplicates(values: list[str]) -> list[str]:
    seen: set[str] = set()
    repeated: list[str] = []
    for value in values:
        if value in seen and value not in repeated:
            repeated.append(value)
        seen.add(value)
    return repeated


def check_value_constraints(root: Element) -> list[IssueData]:
    """Run the value-constraint checks on the template's definition."""
    definition = next((c for c in root if _local(c) == "definition"), None)
    if definition is None:
        return []
    parents = {child: parent for parent in definition.iter() for child in parent}
    issues: list[IssueData] = []

    for el in definition.iter():
        tag = _local(el)
        kind = _xsi(el)

        if tag not in _SKIPPED_INTERVALS and any(_local(c) == "lower_unbounded" for c in el):
            reason = _empty_interval(el)
            if reason:
                node_id, arch_id = _context(el, parents)
                issues.append(
                    _issue(
                        INVALID_RANGE,
                        f"Range in '{tag}' matches no value: {reason}.",
                        "Swap or correct the bounds.",
                        node_id=node_id,
                        archetype_id=arch_id,
                    )
                )

        if kind == "C_DV_ORDINAL":
            symbols = [
                code
                for e in el
                if _local(e) == "list"
                for d in e.iter()
                if _local(d) == "code_string" and (code := (d.text or "").strip())
            ]
            node_id, arch_id = _context(el, parents)
            for symbol in _duplicates(symbols):
                issues.append(
                    _issue(
                        DUPLICATE_ORDINAL,
                        f"C_DV_ORDINAL uses the symbol '{symbol}' for more than one entry.",
                        "Give each ordinal entry its own symbol.",
                        node_id=node_id,
                        archetype_id=arch_id,
                    )
                )

        elif kind == "C_DV_QUANTITY":
            units = [u for e in el if _local(e) == "list" if (u := _text(e, "units")) is not None]
            node_id, arch_id = _context(el, parents)
            for unit in _duplicates(units):
                issues.append(
                    _issue(
                        DUPLICATE_QUANTITY_UNIT,
                        f"C_DV_QUANTITY lists the unit '{unit}' more than once.",
                        "Merge the repeated entries into one.",
                        node_id=node_id,
                        archetype_id=arch_id,
                    )
                )

        elif kind == "C_STRING":
            for child in el:
                if _local(child) != "pattern" or not (child.text and child.text.strip()):
                    continue
                pattern = child.text.strip()
                try:
                    re.compile(pattern)
                except re.error as exc:
                    node_id, arch_id = _context(el, parents)
                    issues.append(
                        _issue(
                            INVALID_STRING_PATTERN,
                            f"C_STRING pattern '{pattern}' is not a valid regular expression: "
                            f"{exc}.",
                            "Fix the pattern. The check uses Python's regex dialect, so a "
                            "Java-only construct may be reported too.",
                            node_id=node_id,
                            archetype_id=arch_id,
                        )
                    )

    return issues
