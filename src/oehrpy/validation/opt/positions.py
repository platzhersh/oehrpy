"""Source positions (line and column) for OPT validation issues.

``xml.etree`` drops positions, so the template is parsed with a tree builder
that records where each element starts. The checks stay position-free: they
report identifiers (``node_id``, ``archetype_id``), and :func:`locate_issues`
maps those back to the element and its position afterwards.

Positions are 1-based and point at the start tag of the element that best
matches the issue: the node for a ``node_id``, the archetype root for an
``archetype_id``, or a top-level element for template-level issues. Issues with
no usable identifier keep ``line=None``. XSD violations carry the line lxml
reported.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from xml.etree.ElementTree import Element, TreeBuilder

import defusedxml.ElementTree as DefusedET  # noqa: N817

from .issue_codes import (
    CONCEPT_SPECIAL_CHARS,
    DRAFT_LIFECYCLE,
    INVALID_LANGUAGE_CODE,
    INVALID_TEMPLATE_ID_FORMAT,
    MISSING_CONCEPT,
    MISSING_DEFINITION,
    MISSING_LANGUAGE,
    MISSING_TEMPLATE_ID,
    NESTED_TERM_DEFINITIONS,
    NO_DESCRIPTION_DETAILS,
)

Positions = dict[Element, tuple[int, int]]
IssueData = dict[str, str | int | None]

# Template-level issues with no identifier: the element to point at, or ""
# for the document element when the problem is that an element is missing.
_TOP_LEVEL_ANCHORS: Mapping[str, str] = {
    INVALID_TEMPLATE_ID_FORMAT: "template_id",
    INVALID_LANGUAGE_CODE: "language",
    CONCEPT_SPECIAL_CHARS: "concept",
    DRAFT_LIFECYCLE: "lifecycle_state",
    NO_DESCRIPTION_DETAILS: "description",
    MISSING_TEMPLATE_ID: "",
    MISSING_CONCEPT: "",
    MISSING_LANGUAGE: "",
    MISSING_DEFINITION: "",
}

_XSD_LINE = re.compile(r"^Line (\d+):")
_AT_CODE = re.compile(r"\bat\d{4}(?:\.\d+)*\b")


class _PositionBuilder(TreeBuilder):
    """Tree builder that records each element's start position."""

    def __init__(self) -> None:
        super().__init__()
        self.positions: Positions = {}
        self.expat: object = None

    def start(self, tag: str, attrs: dict[str, str]) -> Element:
        element = super().start(tag, attrs)
        expat = self.expat
        if expat is not None:
            self.positions[element] = (
                getattr(expat, "CurrentLineNumber", 0),
                getattr(expat, "CurrentColumnNumber", 0) + 1,
            )
        return element


def parse_with_positions(data: str | bytes) -> tuple[Element, Positions]:
    """Parse XML safely (defusedxml) and return the root with element positions.

    Raises the same ``ParseError`` as ``defusedxml.ElementTree.fromstring``.
    """
    builder = _PositionBuilder()
    parser = DefusedET.DefusedXMLParser(target=builder)
    builder.expat = parser.parser
    parser.feed(data)
    root = parser.close()
    if not isinstance(root, Element):
        raise TypeError(f"Expected Element, got {type(root)}")
    return root, builder.positions


def _local(tag: object) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def _child(el: Element, tag: str) -> Element | None:
    return next((c for c in el if _local(c.tag) == tag), None)


def _archetype_id(el: Element) -> str | None:
    archetype = _child(el, "archetype_id")
    value = _child(archetype, "value") if archetype is not None else None
    return value.text.strip() if value is not None and value.text else None


def _scoped_walk(top: Element):  # type: ignore[no-untyped-def]
    """Yield ``top``'s subtree without entering nested archetype roots."""
    stack = [top]
    while stack:
        el = stack.pop()
        yield el
        stack.extend(
            c for c in reversed(list(el)) if isinstance(c.tag, str) and _archetype_id(c) is None
        )


def locate_issues(issues: list[IssueData], root: Element, positions: Positions) -> None:
    """Set ``line`` and ``column`` on each issue dict, where an anchor is found."""
    parents = {child: parent for parent in root.iter() for child in parent}
    roots: dict[str, list[Element]] = {}
    for el in root.iter():
        arch_id = _archetype_id(el)
        if arch_id:
            roots.setdefault(arch_id, []).append(el)

    def anchor_for(issue: IssueData) -> Element | None:
        node_id = issue.get("node_id")
        arch_id = issue.get("archetype_id")
        scopes = roots.get(str(arch_id), []) if arch_id else []
        if node_id:
            node = str(node_id)
            for scope in scopes or [root]:
                found = None
                for el in _scoped_walk(scope) if scopes else scope.iter():
                    if _local(el.tag) == "node_id" and (el.text or "").strip() == node:
                        found = parents.get(el, el)
                        break
                    if found is None and (
                        el.get("code") == node or (el.text or "").strip() == node
                    ):
                        found = el
                if found is not None:
                    return found
        if scopes:
            return scopes[0]
        code = str(issue.get("code"))
        if code in _TOP_LEVEL_ANCHORS:
            tag = _TOP_LEVEL_ANCHORS[code]
            if not tag:
                return root
            return next((el for el in root.iter() if _local(el.tag) == tag), root)
        if code == NESTED_TERM_DEFINITIONS:
            return next(
                (
                    el
                    for el in root.iter()
                    if _local(el.tag) == "term_definitions"
                    and not el.get("code")
                    and el.get("language")
                ),
                None,
            )
        found = _AT_CODE.search(str(issue.get("message") or ""))
        if found:  # e.g. FLAT_PATH_COLLISION names the colliding at-codes
            return next(
                (
                    el
                    for el in root.iter()
                    if _local(el.tag) == "node_id" and el.text and el.text.strip() == found.group(0)
                ),
                None,
            )
        return None

    for issue in issues:
        hinted = issue.pop("_element", None)
        message = str(issue.get("message") or "")
        match = _XSD_LINE.match(message)
        if match:
            issue["line"] = int(match.group(1))
            continue
        target = hinted if isinstance(hinted, Element) else anchor_for(issue)
        if target is not None and target in positions:
            issue["line"], issue["column"] = positions[target]
