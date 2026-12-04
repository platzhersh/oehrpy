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
from .term_definitions import collect_term_definitions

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


def _local_name(el: Element) -> str:
    tag = el.tag
    if not isinstance(tag, str):
        return ""
    return tag.split("}")[-1] if "}" in tag else tag


def _bindings_of(owner: Element) -> list[tuple[str, str]]:
    """Return (code, terminology) pairs from term_bindings directly under owner."""
    bindings: list[tuple[str, str]] = []
    for child in owner:
        if _local_name(child) != "term_bindings":
            continue
        terminology = child.get("terminology", "")
        for item in child:
            if _local_name(item) == "items":
                code = item.get("code", "")
                if code:
                    bindings.append((code, terminology))
    return bindings


def _own_node_ids(owner: Element) -> set[str]:
    """Node IDs of an archetype's own subtree.

    Does not descend into nested archetype roots (elements that carry their
    own term_bindings), because at-codes repeat across archetypes.
    """
    node_ids: set[str] = set()
    stack = list(owner)
    while stack:
        el = stack.pop()
        name = _local_name(el)
        if name == "term_bindings" or name == "term_definitions":
            continue
        if any(_local_name(c) == "term_bindings" for c in el):
            continue  # nested archetype root: own scope
        if name == "node_id" and el.text and el.text.strip():
            node_ids.add(el.text.strip())
        stack.extend(el)
    return node_ids


def check_ontology_completeness(
    root: Element,
    ns: dict[str, str],
    language: str = "en",
) -> list[IssueData]:
    """Check that every node_id has a corresponding term definition."""
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues

    node_ids = _collect_node_ids(definition)
    term_defs = collect_term_definitions(root, language)

    for nid in sorted(node_ids):
        # Skip empty-ish node IDs
        if not nid.startswith("at"):
            continue
        if nid not in term_defs:
            issues.append(
                _make_issue(
                    MISSING_TERM_DEF,
                    f"node_id '{nid}' has no term definition in language '{language}'.",
                    node_id=nid,
                    suggestion=(
                        f"Add a term_definition entry for '{nid}' in the ontology section."
                    ),
                )
            )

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
) -> list[IssueData]:
    """Check that terminology bindings reference existing node_ids."""
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues

    available = _collect_terminologies_available(root)

    # Each scope: (bindings, node ids bindings must resolve against,
    # codes that have a term definition in the same scope).
    # Template level: the whole definition tree. Flattened archetype roots:
    # only their own subtree. A flattened OPT keeps the full archetype
    # ontology (terms and bindings) even for nodes the template excluded, so
    # a binding whose node is gone is only an error if it also has no term.
    scopes: list[tuple[list[tuple[str, str]], set[str], set[str] | None]] = [
        (_bindings_of(root), _collect_node_ids(definition), None)
    ]
    ontology = _find_child(root, "ontology")
    if ontology is not None:
        scopes.append((_bindings_of(ontology), _collect_node_ids(definition), None))
    for el in definition.iter():
        if any(_local_name(c) == "term_bindings" for c in el):
            scopes.append(
                (
                    _bindings_of(el),
                    _own_node_ids(el),
                    set(collect_term_definitions(el)),
                )
            )

    # Track which terminology IDs we've already flagged to avoid duplicates
    flagged_terminologies: set[str] = set()

    for bindings, node_ids, local_terms in scopes:
        for code, terminology in bindings:
            if (
                code.startswith("at")
                and code not in node_ids
                and (local_terms is None or code not in local_terms)
            ):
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

    term_defs = collect_term_definitions(root, language)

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
            has_term = node_id in term_defs and bool(term_defs[node_id])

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
    issues.extend(check_terminology_bindings(root, ns))
    issues.extend(check_mandatory_node_names(root, ns, language))
    return issues
