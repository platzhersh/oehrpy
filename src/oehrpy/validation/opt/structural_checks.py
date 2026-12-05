"""Category C: Structural warning checks for OPT validation.

Detects suspicious patterns that are not necessarily errors but worth flagging.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Literal
from xml.etree.ElementTree import Element

from .flat_impact import to_flat_segment
from .issue_codes import (
    ARCHETYPE_OVERUSE,
    CONCEPT_SPECIAL_CHARS,
    DRAFT_LIFECYCLE,
    DUPLICATE_CONSTRAINT_NAME,
    NESTED_TERM_DEFINITIONS,
    NO_DESCRIPTION_DETAILS,
    PROHIBITED_NODE_IN_TREE,
    SLOT_FILLING_MISMATCH,
    SPECIAL_CHARS_IN_NAME,
    UNCONSTRAINED_ARCHETYPE_SLOT,
    UNSTABLE_ARCHETYPE_VERSION,
)
from .term_definitions import has_nested_term_definitions, iter_term_texts_in_context

IssueData = dict[str, str | None]

OPT_NAMESPACE = "http://schemas.openehr.org/v1"

# Characters that complicate FLAT paths
FLAT_PATH_SPECIAL_CHARS = re.compile(r"[/\\|:]")


def _ns(tag: str) -> str:
    return f"{{{OPT_NAMESPACE}}}{tag}"


def _find_child(element: Element, tag: str) -> Element | None:
    """Find a child element, trying namespaced then plain tag.

    Uses ``is not None`` to avoid ElementTree's falsy empty-element gotcha.
    """
    result = element.find(_ns(tag))
    if result is not None:
        return result
    result = element.find(tag)
    if result is not None:
        return result
    return None


def _make_issue(
    code: str,
    message: str,
    severity: Literal["error", "warning", "info"] = "warning",
    xpath: str | None = None,
    node_id: str | None = None,
    archetype_id: str | None = None,
    suggestion: str | None = None,
) -> IssueData:
    return {
        "severity": severity,
        "category": "structural",
        "code": code,
        "message": message,
        "xpath": xpath,
        "node_id": node_id,
        "archetype_id": archetype_id,
        "suggestion": suggestion,
    }


def _find_text(element: Element, path: str, ns: dict[str, str]) -> str | None:
    ns_path = "/".join(
        f"opt:{p}" if p and not p.startswith(".") and ":" not in p else p for p in path.split("/")
    )
    el = element.find(ns_path, ns)
    if el is not None and el.text:
        return el.text.strip()
    el = element.find(path)
    if el is not None and el.text:
        return el.text.strip()
    return None


def check_lifecycle_state(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn if lifecycle_state is not 'published'."""
    issues: list[IssueData] = []

    state = _find_text(root, "description/lifecycle_state", ns)
    if state and state.lower() not in ("published",):
        issues.append(
            _make_issue(
                DRAFT_LIFECYCLE,
                f"description/lifecycle_state is '{state}'. "
                "Templates in non-published state may change.",
                xpath="/template/description/lifecycle_state",
            )
        )

    return issues


def check_archetype_versions(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn about v0 archetype references."""
    issues: list[IssueData] = []

    for el in root.iter():
        tag = el.tag
        if isinstance(tag, str):
            local = tag.split("}")[-1] if "}" in tag else tag
            if local == "value" and el.text and el.text.strip():
                text = el.text.strip()
                if text.startswith("openEHR-") and text.endswith(".v0"):
                    issues.append(
                        _make_issue(
                            UNSTABLE_ARCHETYPE_VERSION,
                            f"Archetype '{text}' uses v0 (experimental/unstable).",
                            archetype_id=text,
                            suggestion="Consider using a stable version (v1+).",
                        )
                    )

    return issues


def check_prohibited_nodes(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn about nodes with max=0 (prohibited) that exist in the tree."""
    issues: list[IssueData] = []

    for el in root.iter():
        tag = el.tag
        if isinstance(tag, str):
            local = tag.split("}")[-1] if "}" in tag else tag
            if local == "occurrences":
                upper_el = _find_child(el, "upper")
                upper_unbounded = _find_text(el, "upper_unbounded", ns)
                if (
                    upper_el is not None
                    and upper_el.text
                    and upper_el.text.strip() == "0"
                    and upper_unbounded != "true"
                ):
                    # Walk up isn't directly supported, so we note it generically
                    issues.append(
                        _make_issue(
                            PROHIBITED_NODE_IN_TREE,
                            "Node with max=0 (prohibited) exists in the definition tree. "
                            "This node will never be instantiated.",
                            suggestion=(
                                "Remove the prohibited node from the template, "
                                "or set max >= 1 if the node should be allowed."
                            ),
                        )
                    )

    return issues


def check_archetype_slots(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn about ARCHETYPE_SLOT with no include/exclude expressions."""
    issues: list[IssueData] = []

    xsi_ns = "http://www.w3.org/2001/XMLSchema-instance"

    for el in root.iter():
        xsi_type = el.get(f"{{{xsi_ns}}}type", "")
        local_type = xsi_type.split(":")[-1] if ":" in xsi_type else xsi_type

        if local_type == "ARCHETYPE_SLOT":
            has_includes = _find_child(el, "includes") is not None
            has_excludes = _find_child(el, "excludes") is not None
            if not has_includes and not has_excludes:
                issues.append(
                    _make_issue(
                        UNCONSTRAINED_ARCHETYPE_SLOT,
                        "ARCHETYPE_SLOT with no include/exclude expressions. "
                        "This slot accepts any archetype.",
                    )
                )

    return issues


def check_concept_special_chars(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn if concept name contains characters that complicate FLAT paths."""
    issues: list[IssueData] = []

    concept = _find_text(root, "concept", ns)
    if concept and re.search(r"[^a-zA-Z0-9 _]", concept):
        issues.append(
            _make_issue(
                CONCEPT_SPECIAL_CHARS,
                f"Template concept '{concept}' contains special characters "
                f"and maps to FLAT prefix '{to_flat_segment(concept)}'.",
                xpath="/template/concept",
                suggestion=(
                    "EHRBase derives the FLAT path prefix from the concept name. "
                    "After upload, confirm it with the Web Template or a generated example "
                    "(EHRBaseClient.get_template_example, detail_level=medium)."
                ),
            )
        )

    return issues


def check_description_details(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn if description/details is missing."""
    issues: list[IssueData] = []

    details = root.find(f"{_ns('description')}/{_ns('details')}")
    if details is None:
        details = root.find("description/details")
    if details is None:
        issues.append(
            _make_issue(
                NO_DESCRIPTION_DETAILS,
                "No description/details provided. Consider adding documentation.",
                xpath="/template/description/details",
            )
        )

    return issues


def check_archetype_overuse(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn if the same archetype is used more than 3 times."""
    issues: list[IssueData] = []

    archetype_counts: Counter[str] = Counter()
    for el in root.iter():
        tag = el.tag
        if isinstance(tag, str):
            local = tag.split("}")[-1] if "}" in tag else tag
            if local == "value" and el.text and el.text.strip():
                text = el.text.strip()
                if text.startswith("openEHR-"):
                    archetype_counts[text] += 1

    for arch_id, count in archetype_counts.items():
        if count > 3:
            issues.append(
                _make_issue(
                    ARCHETYPE_OVERUSE,
                    f"Archetype '{arch_id}' is used {count} times in the template.",
                    archetype_id=arch_id,
                    suggestion=(
                        "Using the same archetype many times may indicate over-specialization."
                    ),
                )
            )

    return issues


def check_term_name_special_chars(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn about term definition names with FLAT-path-problematic characters."""
    issues: list[IssueData] = []

    for term in iter_term_texts_in_context(root):
        if FLAT_PATH_SPECIAL_CHARS.search(term.text):
            issues.append(
                _make_issue(
                    SPECIAL_CHARS_IN_NAME,
                    f"Term name '{term.text}' contains characters "
                    "(/, \\, |, :) that complicate FLAT paths.",
                    xpath=term.xpath,
                    node_id=term.code,
                    archetype_id=term.archetype_id,
                )
            )

    return issues


def check_nested_term_definitions(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn about term definitions grouped by language (archetype style).

    OPT 1.4 has one ``<term_definitions code="...">`` element per code. EHRBase 2.33 answers an
    upload of the nested ``<term_definitions language="...">`` form with an opaque HTTP 500.
    """
    if not has_nested_term_definitions(root):
        return []
    return [
        _make_issue(
            NESTED_TERM_DEFINITIONS,
            "term_definitions are grouped by language (archetype style). EHRBase 2.33 rejects "
            "this form of an OPT with HTTP 500.",
            suggestion=(
                'Use one <term_definitions code="at0000"> element per code, without a language '
                "attribute."
            ),
        )
    ]


_XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
_ARCHETYPE_ID_RE = re.compile(r"^openEHR-EHR-([A-Z_]+)\.")


def _local(tag: object) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def _xsi_local_type(el: Element) -> str:
    xsi_type = el.get(_XSI_TYPE, "")
    return xsi_type.split(":")[-1]


def _child_text(element: Element, tag: str) -> str | None:
    child = _find_child(element, tag)
    if child is not None and child.text and child.text.strip():
        return child.text.strip()
    return None


def check_slot_filling_mismatch(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn when an archetype root's RM type contradicts its archetype ID.

    An OPT replaces a filled slot with a ``C_ARCHETYPE_ROOT``, so the slot's own
    include patterns are no longer present. What remains checkable is that the
    filling is internally consistent: ``openEHR-EHR-<RM_TYPE>.<name>.vN`` must
    agree with the node's ``rm_type_name``. A mismatch means the filling cannot
    have come from a slot of that RM type.
    """
    issues: list[IssueData] = []

    for el in root.iter():
        if _xsi_local_type(el) != "C_ARCHETYPE_ROOT":
            continue
        rm_type = _child_text(el, "rm_type_name")
        arch_el = _find_child(el, "archetype_id")
        arch_id = _child_text(arch_el, "value") if arch_el is not None else None
        if not rm_type or not arch_id:
            continue
        match = _ARCHETYPE_ID_RE.match(arch_id)
        if match is None:
            continue  # malformed IDs are reported by the well-formedness checks
        if match.group(1) != rm_type:
            issues.append(
                _make_issue(
                    SLOT_FILLING_MISMATCH,
                    f"Archetype '{arch_id}' is declared as RM type '{rm_type}' "
                    f"but its ID says '{match.group(1)}'. It does not fit the slot "
                    "it fills.",
                    archetype_id=arch_id,
                    suggestion=(
                        "Fill the slot with an archetype of the slot's RM type, "
                        "or fix the template in the editor and re-export."
                    ),
                )
            )

    return issues


def _explicit_name(obj: Element) -> str | None:
    """Return the constrained ``name/value`` of an object, if it has one."""
    for attr in obj:
        if _local(attr.tag) != "attributes" or _child_text(attr, "rm_attribute_name") != "name":
            continue
        for name_obj in attr:
            if _local(name_obj.tag) != "children":
                continue
            for name_attr in name_obj:
                if (
                    _local(name_attr.tag) == "attributes"
                    and _child_text(name_attr, "rm_attribute_name") == "value"
                ):
                    for value_obj in name_attr:
                        if _local(value_obj.tag) != "children":
                            continue
                        for item in value_obj.iter():
                            if _local(item.tag) == "list" and item.text and item.text.strip():
                                return item.text.strip()
    return None


def check_duplicate_constraint_names(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Warn about sibling objects under one attribute that can't be told apart.

    Two siblings collide when they share an RM type and either the same
    explicit name constraint, or (with no name constraint) the same node ID.
    Both produce identical FLAT path segments.
    """
    issues: list[IssueData] = []

    for attribute in root.iter():
        if _local(attribute.tag) != "attributes":
            continue
        groups: dict[tuple[str, str, str], int] = {}
        for child in attribute:
            if _local(child.tag) != "children":
                continue
            rm_type = _child_text(child, "rm_type_name")
            if not rm_type or _xsi_local_type(child) == "ARCHETYPE_SLOT":
                continue
            name = _explicit_name(child)
            if name is not None:
                key = (rm_type, "name", name.lower())
            elif _xsi_local_type(child) == "C_ARCHETYPE_ROOT":
                # Every archetype root has node ID at0000; the archetype ID identifies it.
                arch_el = _find_child(child, "archetype_id")
                arch_id = _child_text(arch_el, "value") if arch_el is not None else None
                if not arch_id:
                    continue
                key = (rm_type, "archetype", arch_id)
            else:
                node_id = _child_text(child, "node_id")
                if not node_id:
                    continue
                key = (rm_type, "node_id", node_id)
            groups[key] = groups.get(key, 0) + 1

        attr_name = _child_text(attribute, "rm_attribute_name") or "?"
        for (rm_type, kind, value), count in groups.items():
            if count > 1:
                what = {
                    "name": f"the name '{value}'",
                    "archetype": f"archetype '{value}' without distinct names",
                }.get(kind, f"node ID '{value}'")
                issues.append(
                    _make_issue(
                        DUPLICATE_CONSTRAINT_NAME,
                        f"{count} {rm_type} nodes under attribute '{attr_name}' share "
                        f"{what}. They cannot be told apart in FLAT paths.",
                        node_id=value if kind == "node_id" else None,
                        suggestion="Give each sibling a distinct name constraint.",
                    )
                )

    return issues


def run_structural_checks(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Run all Category C structural warning checks.

    Args:
        root: Parsed XML root element.
        ns: Namespace dict.

    Returns:
        List of issue dicts.
    """
    issues: list[IssueData] = []
    issues.extend(check_lifecycle_state(root, ns))
    issues.extend(check_archetype_versions(root, ns))
    issues.extend(check_prohibited_nodes(root, ns))
    issues.extend(check_archetype_slots(root, ns))
    issues.extend(check_concept_special_chars(root, ns))
    issues.extend(check_description_details(root, ns))
    issues.extend(check_archetype_overuse(root, ns))
    issues.extend(check_term_name_special_chars(root, ns))
    issues.extend(check_nested_term_definitions(root, ns))
    issues.extend(check_slot_filling_mismatch(root, ns))
    issues.extend(check_duplicate_constraint_names(root, ns))
    return issues
