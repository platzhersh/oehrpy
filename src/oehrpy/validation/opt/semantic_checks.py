"""Category B: Semantic integrity checks for OPT validation.

Validates ontology completeness, terminology binding consistency,
and mandatory node name coverage.
"""

from __future__ import annotations

import difflib
import re
from typing import Literal
from xml.etree.ElementTree import Element

from .bmm import base_type, load_rm_model
from .issue_codes import (
    ATTRIBUTE_KIND_MISMATCH,
    INVALID_ATTRIBUTE_CHILD_TYPE,
    MANDATORY_NODE_NO_NAME,
    MISSING_CODE_LIST_TERM,
    MISSING_TERM_DEF,
    ORPHAN_TERMINOLOGY_BINDING,
    UNKNOWN_RM_ATTRIBUTE,
    UNKNOWN_TERMINOLOGY_ID,
    UNRESOLVED_INTERNAL_REF,
)
from .language_checks import check_translations
from .term_definitions import build_term_scopes, collect_term_definitions
from .value_checks import check_value_constraints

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


_XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"


def _xsi_type(el: Element) -> str:
    return el.get(_XSI_TYPE, "").split(":")[-1]


def _child_text(element: Element, tag: str) -> str | None:
    for child in element:
        if _local_name(child) == tag and child.text and child.text.strip():
            return child.text.strip()
    return None


def _archetype_id_of(element: Element) -> str | None:
    for child in element:
        if _local_name(child) == "archetype_id":
            return _child_text(child, "value")
    return None


def _parent_map(definition: Element) -> dict[Element, Element]:
    return {child: parent for parent in definition.iter() for child in parent}


def _archetype_root_of(element: Element, parents: dict[Element, Element]) -> Element | None:
    current: Element | None = element
    while current is not None:
        if _archetype_id_of(current) is not None:
            return current
        current = parents.get(current)
    return None


def check_code_list_terms(
    root: Element,
    ns: dict[str, str],
    language: str = "en",
) -> list[IssueData]:
    """Check that local at-codes in C_CODE_PHRASE code lists are defined.

    A coded text constrained to ``local::at0012`` needs ``at0012`` in the term
    definitions of its archetype; otherwise a CDR cannot resolve the value's
    text and EHRBase rejects or mislabels the data.
    """
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues
    scopes = build_term_scopes(root, definition, language)
    parents = _parent_map(definition)

    for el in definition.iter():
        if _xsi_type(el) != "C_CODE_PHRASE":
            continue
        terminology = None
        for child in el:
            if _local_name(child) == "terminology_id":
                terminology = _child_text(child, "value")
        if terminology != "local":
            continue
        terms = scopes.get(el, {})
        for child in el:
            if _local_name(child) != "code_list" or not child.text:
                continue
            code = child.text.strip()
            if not code.startswith("at") or code in terms:
                continue
            arch_root = _archetype_root_of(el, parents)
            arch_id = _archetype_id_of(arch_root) if arch_root is not None else None
            issues.append(
                _make_issue(
                    MISSING_CODE_LIST_TERM,
                    f"Code list entry 'local::{code}' has no term definition in "
                    f"language '{language}'.",
                    node_id=code,
                    archetype_id=arch_id,
                    suggestion=f"Add a term definition for '{code}' to the archetype, "
                    "or remove it from the code list.",
                )
            )

    return issues


# One path segment: ``attr`` or ``attr[predicate]``.
_PATH_SEGMENT = re.compile(r"([a-z_][a-z0-9_]*)(?:\[([^\]]*)\])?")


def _path_segments(path: str) -> list[tuple[str, str | None]] | None:
    """Split an archetype path into ``(attribute, node_id_or_archetype_id)`` pairs.

    Only the node ID (or archetype ID) of a predicate is kept; name
    predicates such as ``[at0002, 'Apgar 1']`` or ``[at0002 and name/value='x']``
    narrow a match but are not needed to know the target exists.
    """
    segments: list[tuple[str, str | None]] = []
    for part in path.strip("/").split("/"):
        if not part:
            continue
        match = _PATH_SEGMENT.fullmatch(part.strip())
        if match is None:
            return None
        predicate = match.group(2)
        key = re.split(r",| and ", predicate)[0].strip() if predicate else None
        segments.append((match.group(1), key or None))
    return segments


def _resolve(start: Element, segments: list[tuple[str, str | None]]) -> bool:
    """True when ``segments`` lead from ``start`` to at least one object node."""
    current = [start]
    for attr_name, key in segments:
        following: list[Element] = []
        for obj in current:
            for attr in obj:
                if _local_name(attr) != "attributes":
                    continue
                if _child_text(attr, "rm_attribute_name") != attr_name:
                    continue
                for child in attr:
                    if _local_name(child) != "children":
                        continue
                    if key is None or key in (
                        _child_text(child, "node_id"),
                        _archetype_id_of(child),
                    ):
                        following.append(child)
        if not following:
            return False
        current = following
    return True


def check_internal_refs(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Check that every ARCHETYPE_INTERNAL_REF target_path points at a node.

    The path is resolved from the enclosing archetype root (ADL semantics) and,
    since some tools rewrite it to a template-level path, from the template's
    definition. A path that resolves from neither is reported as a warning.
    """
    issues: list[IssueData] = []

    definition = _find_child(root, "definition")
    if definition is None:
        return issues
    parents = _parent_map(definition)

    for el in definition.iter():
        if _xsi_type(el) != "ARCHETYPE_INTERNAL_REF":
            continue
        target = _child_text(el, "target_path")
        if target is None:
            continue
        arch_root = _archetype_root_of(el, parents)
        arch_id = _archetype_id_of(arch_root) if arch_root is not None else None
        segments = _path_segments(target)
        if segments is not None and any(
            _resolve(start, segments) for start in (arch_root, definition) if start is not None
        ):
            continue
        issues.append(
            _make_issue(
                UNRESOLVED_INTERNAL_REF,
                f"Internal reference target_path '{target}' does not point at a node "
                "in the template.",
                severity="warning",
                node_id=_child_text(el, "node_id"),
                archetype_id=arch_id,
                suggestion="Point the reference at an existing node, or replace it with "
                "an explicit constraint.",
            )
        )

    return issues


def check_rm_model(root: Element, ns: dict[str, str]) -> list[IssueData]:
    """Check attributes and their children against the openEHR RM (BMM).

    For every constrained object whose ``rm_type_name`` is an RM class, each
    ``<attributes>`` entry is checked for:

    * UNKNOWN_RM_ATTRIBUTE: the attribute is not a property of the class (own
      or inherited), e.g. ``ELEMENT.null_flavor`` for ``null_flavour``.
    * INVALID_ATTRIBUTE_CHILD_TYPE: a child's type is not the attribute's
      declared type or one of its descendants, e.g. a ``DV_TEXT`` under
      ``DV_QUANTITY.magnitude``.
    * ATTRIBUTE_KIND_MISMATCH: ``C_MULTIPLE_ATTRIBUTE`` on a single-valued
      property, or ``C_SINGLE_ATTRIBUTE`` on a container.

    Types that are not RM classes (primitives such as ``STRING``) and open
    generic parameters (``EVENT.data``) are not checked.
    """
    issues: list[IssueData] = []
    definition = _find_child(root, "definition")
    if definition is None:
        return issues
    model = load_rm_model()
    parents = _parent_map(definition)

    for node in definition.iter():
        owner_type = base_type(_child_text(node, "rm_type_name") or "")
        if not model.has_class(owner_type):
            continue
        properties = model.properties(owner_type)
        for attribute in node:
            if _local_name(attribute) != "attributes":
                continue
            name = _child_text(attribute, "rm_attribute_name")
            if name is None:
                continue
            arch_root = _archetype_root_of(node, parents)
            arch_id = _archetype_id_of(arch_root) if arch_root is not None else None
            node_id = _child_text(node, "node_id")
            where = f"{owner_type}.{name}"
            prop = properties.get(name)
            if prop is None:
                close = difflib.get_close_matches(name, properties, n=1)
                hint = f" Did you mean '{close[0]}'?" if close else ""
                issues.append(
                    _make_issue(
                        UNKNOWN_RM_ATTRIBUTE,
                        f"'{name}' is not an attribute of RM type {owner_type}.{hint}",
                        severity="warning",
                        node_id=node_id,
                        archetype_id=arch_id,
                        suggestion=f"Remove the constraint on {where}"
                        + (f" or rename it to '{close[0]}'." if close else "."),
                    )
                )
                continue

            kind = _xsi_type(attribute)
            if (kind == "C_MULTIPLE_ATTRIBUTE" and not prop.is_container) or (
                kind == "C_SINGLE_ATTRIBUTE" and prop.is_container
            ):
                expected = "multiple" if prop.is_container else "single"
                issues.append(
                    _make_issue(
                        ATTRIBUTE_KIND_MISMATCH,
                        f"{where} is a {expected}-valued attribute in the RM but the template "
                        f"declares it as {kind}.",
                        severity="warning",
                        node_id=node_id,
                        archetype_id=arch_id,
                        suggestion=f"Declare {where} as a {expected}-valued attribute.",
                    )
                )

            if prop.type is None or not model.has_class(prop.type):
                continue
            for child in attribute:
                if _local_name(child) != "children":
                    continue
                child_type = base_type(_child_text(child, "rm_type_name") or "")
                if not model.has_class(child_type) or model.conforms_to(child_type, prop.type):
                    continue
                issues.append(
                    _make_issue(
                        INVALID_ATTRIBUTE_CHILD_TYPE,
                        f"{child_type} is not allowed under {where}: the RM declares it as "
                        f"{prop.type}.",
                        severity="warning",
                        node_id=_child_text(child, "node_id"),
                        archetype_id=arch_id,
                        suggestion=f"Use {prop.type} or one of its subtypes.",
                    )
                )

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
    issues.extend(check_code_list_terms(root, ns, language))
    issues.extend(check_internal_refs(root, ns))
    issues.extend(check_rm_model(root, ns))
    issues.extend(check_value_constraints(root))
    issues.extend(check_translations(root, language))
    return issues
