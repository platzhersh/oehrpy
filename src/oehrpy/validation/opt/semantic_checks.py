"""Category B: Semantic integrity checks for OPT validation.

Validates ontology completeness, terminology binding consistency,
and mandatory node name coverage.
"""

from __future__ import annotations

from typing import Literal
from xml.etree.ElementTree import Element

from .issue_codes import (
    MANDATORY_NODE_NO_NAME,
    MISSING_TERM_DEF,
    ORPHAN_TERMINOLOGY_BINDING,
    UNKNOWN_TERMINOLOGY_ID,
)
from .terms import build_term_scopes

IssueData = dict[str, str | None]

# OPT namespace
OPT_NAMESPACE = "http://schemas.openehr.org/v1"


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
    severity: Literal["error", "warning", "info"] = "error",
    xpath: str | None = None,
    node_id: str | None = None,
    archetype_id: str | None = None,
    suggestion: str | None = None,
) -> IssueData:
    return {
        "severity": severity,
        "category": "semantic",
        "code": code,
        "message": message,
        "xpath": xpath,
        "node_id": node_id,
        "archetype_id": archetype_id,
        "suggestion": suggestion,
    }


def _collect_node_ids(element: Element) -> set[str]:
    """Collect all node_id values from the definition tree."""
    node_ids: set[str] = set()
    for el in element.iter():
        tag = el.tag
        if isinstance(tag, str):
            local = tag.split("}")[-1] if "}" in tag else tag
            if local == "node_id" and el.text and el.text.strip():
                nid = el.text.strip()
                if nid:  # Skip empty node_ids
                    node_ids.add(nid)
    return node_ids


def _collect_terminology_bindings(
    root: Element,
) -> list[tuple[str, str, Element]]:
    """Collect terminology bindings as (code, terminology_id, term_bindings) triples."""
    bindings: list[tuple[str, str, Element]] = []

    for el in root.iter():
        tag = el.tag
        if isinstance(tag, str):
            local = tag.split("}")[-1] if "}" in tag else tag
            if local == "term_bindings":
                terminology = el.get("terminology", "")
                for item in el:
                    item_tag = item.tag
                    if isinstance(item_tag, str):
                        item_local = item_tag.split("}")[-1] if "}" in item_tag else item_tag
                        if item_local == "items":
                            code = item.get("code", "")
                            if code:
                                bindings.append((code, terminology, el))

    return bindings


def check_ontology_completeness(
    root: Element,
    ns: dict[str, str],
    language: str = "en",
) -> list[IssueData]:
    """Check that every node_id has a term definition in its archetype."""
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues

    scopes = build_term_scopes(root, definition, language)
    reported: set[tuple[str | None, str]] = set()

    stack: list[tuple[Element, str | None]] = [(definition, None)]
    while stack:
        el, archetype_id = stack.pop()
        arch_el = _find_child(el, "archetype_id")
        if arch_el is not None:
            val = _find_child(arch_el, "value")
            if val is not None and val.text and val.text.strip():
                archetype_id = val.text.strip()

        node_id_el = _find_child(el, "node_id")
        nid = node_id_el.text.strip() if node_id_el is not None and node_id_el.text else ""
        if (
            nid.startswith("at")
            and nid not in scopes.get(el, {})
            and (archetype_id, nid) not in reported
        ):
            reported.add((archetype_id, nid))
            where = f" in archetype '{archetype_id}'" if archetype_id else ""
            issues.append(
                _make_issue(
                    MISSING_TERM_DEF,
                    f"node_id '{nid}'{where} has no term definition in language '{language}'.",
                    node_id=nid,
                    archetype_id=archetype_id,
                    suggestion=(
                        f'Add a <term_definitions code="{nid}"> entry to the archetype root.'
                    ),
                )
            )

        for child in el:
            if isinstance(child.tag, str):
                stack.append((child, archetype_id))

    issues.sort(key=lambda i: (i["archetype_id"] or "", i["node_id"] or ""))
    return issues


def _collect_terminologies_available(root: Element) -> set[str]:
    """Return the set of terminology IDs declared in <terminologies_available>."""
    ids: set[str] = set()
    for el in root.iter():
        tag = el.tag
        if isinstance(tag, str):
            local = tag.split("}")[-1] if "}" in tag else tag
            if local == "terminologies_available":
                # Each child element's text is one terminology ID
                for child in el:
                    if child.text and child.text.strip():
                        ids.add(child.text.strip())
                    # Also handle <string> children used in some OPT serialisers
                    for sub in child:
                        sub_tag = sub.tag
                        if isinstance(sub_tag, str):
                            sub_local = sub_tag.split("}")[-1] if "}" in sub_tag else sub_tag
                            if sub_local in ("string", "value") and sub.text and sub.text.strip():
                                ids.add(sub.text.strip())
    return ids


def check_terminology_bindings(
    root: Element,
    ns: dict[str, str],
    language: str = "en",
) -> list[IssueData]:
    """Check that terminology bindings reference codes that exist.

    In OPT 1.4 each archetype root carries the archetype's full set of term
    bindings, including bindings for nodes the template excludes. Such a
    binding is fine as long as its code is defined in that archetype's term
    definitions; only codes unknown to the archetype are orphans.
    """
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues

    node_ids = _collect_node_ids(definition)
    scopes = build_term_scopes(root, definition, language)
    bindings = _collect_terminology_bindings(root)
    available = _collect_terminologies_available(root)

    # Track which terminology IDs we've already flagged to avoid duplicates
    flagged_terminologies: set[str] = set()

    for code, terminology, bindings_el in bindings:
        archetype_terms = scopes.get(bindings_el, {})
        if code.startswith("at") and code not in node_ids and code not in archetype_terms:
            issues.append(
                _make_issue(
                    ORPHAN_TERMINOLOGY_BINDING,
                    f"Terminology binding for '{code}' (terminology: {terminology}) "
                    "references a node_id not present in the definition tree.",
                    node_id=code,
                    suggestion=(
                        f"Remove the orphan binding for '{code}' or add "
                        "the corresponding node to the definition."
                    ),
                )
            )

        if (
            available
            and terminology
            and terminology not in available
            and terminology not in flagged_terminologies
        ):
            flagged_terminologies.add(terminology)
            issues.append(
                _make_issue(
                    UNKNOWN_TERMINOLOGY_ID,
                    f"Terminology binding references '{terminology}' which is not "
                    "declared in terminologies_available.",
                    suggestion=(
                        f"Add '{terminology}' to <terminologies_available> "
                        "or correct the terminology attribute."
                    ),
                )
            )

    return issues


def check_mandatory_node_names(
    root: Element,
    ns: dict[str, str],
    language: str = "en",
) -> list[IssueData]:
    """Check that mandatory nodes (min >= 1) have resolvable names."""
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues

    scopes = build_term_scopes(root, definition, language)

    def _check_element(el: Element, path: str) -> None:
        # Get node_id
        node_id_el = _find_child(el, "node_id")
        node_id = ""
        if node_id_el is not None and node_id_el.text:
            node_id = node_id_el.text.strip()

        # Check occurrences
        occ = _find_child(el, "occurrences")
        is_mandatory = False
        if occ is not None:
            lower_el = _find_child(occ, "lower")
            if lower_el is not None and lower_el.text:
                try:
                    lower = int(lower_el.text.strip())
                    is_mandatory = lower >= 1
                except ValueError:
                    pass

        if is_mandatory and node_id and node_id.startswith("at"):
            # Check if there's a name element
            name_el = _find_child(el, "name")
            has_name = False
            if name_el is not None:
                val = _find_child(name_el, "value")
                if val is not None and val.text and val.text.strip():
                    has_name = True

            # Check term definitions
            term_defs = scopes.get(el, {})
            has_term = bool(term_defs.get(node_id))

            if not has_name and not has_term:
                issues.append(
                    _make_issue(
                        MANDATORY_NODE_NO_NAME,
                        f"Mandatory node '{node_id}' at '{path}' has no resolvable name "
                        "(no <name> element and no term definition).",
                        node_id=node_id,
                        suggestion=(
                            f"Add a term_definition for '{node_id}' or add a "
                            "<name><value>...</value></name> element."
                        ),
                    )
                )

        # Recurse
        child_path = f"{path}/{node_id}" if node_id else path
        for child in el:
            _check_element(child, child_path)

    _check_element(definition, "/definition")

    return issues


def run_semantic_checks(
    root: Element,
    ns: dict[str, str],
    language: str = "en",
) -> list[IssueData]:
    """Run all Category B semantic integrity checks.

    Args:
        root: Parsed XML root element.
        ns: Namespace dict.
        language: Primary template language.

    Returns:
        List of issue dicts.
    """
    issues: list[IssueData] = []
    issues.extend(check_ontology_completeness(root, ns, language))
    issues.extend(check_terminology_bindings(root, ns, language))
    issues.extend(check_mandatory_node_names(root, ns, language))
    return issues
