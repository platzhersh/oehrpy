"""Term definition lookup for OPT validation.

at-codes are local to an archetype: ``at0000`` in the composition root and
``at0000`` in an embedded CLUSTER are different nodes with different names.
In OPT 1.4 (as produced by Archetype Designer and accepted by EHRbase) every
archetype root (``<definition>`` and each ``C_ARCHETYPE_ROOT``) carries its
own term definitions as direct children::

    <term_definitions code="at0000">
      <items id="text">Medication list</items>
      <items id="description">...</items>
    </term_definitions>

An older, ADL-ontology-like layout is also accepted, where definitions are
grouped by language and apply template-wide::

    <term_definitions language="en">
      <items code="at0000"><items id="text"><value>...</value></items></items>
    </term_definitions>

:func:`build_term_scopes` resolves, for every element in the definition
tree, the term definitions that apply to node_ids at that element.
"""

from __future__ import annotations

from xml.etree.ElementTree import Element

TermScope = dict[str, str]


def _local(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.split("}")[-1] if "}" in tag else tag


def _child(element: Element, name: str) -> Element | None:
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _text_item(element: Element) -> str | None:
    """Return the text of the ``<items id="text">`` child of *element*."""
    for sub in element:
        if _local(sub.tag) != "items" or sub.get("id", "") != "text":
            continue
        value = _child(sub, "value")
        if value is not None and value.text and value.text.strip():
            return value.text.strip()
        if sub.text and sub.text.strip():
            return sub.text.strip()
    return None


def _legacy_terms(root: Element, language: str) -> TermScope:
    """Collect template-wide ``<term_definitions language="...">`` entries."""
    terms: TermScope = {}
    for el in root.iter():
        if _local(el.tag) != "term_definitions" or el.get("language", "") != language:
            continue
        for item in el:
            if _local(item.tag) != "items":
                continue
            code = item.get("code", "")
            if code:
                terms[code] = _text_item(item) or ""
    return terms


def _own_terms(element: Element) -> TermScope | None:
    """Term definitions declared on an archetype root, or None if not a root."""
    if _child(element, "archetype_id") is None:
        return None
    terms: TermScope = {}
    for child in element:
        if _local(child.tag) != "term_definitions":
            continue
        code = child.get("code", "")
        if code:
            terms[code] = _text_item(child) or ""
    return terms


def build_term_scopes(
    root: Element, definition: Element, language: str
) -> dict[Element, TermScope]:
    """Map every element under *definition* to the term definitions in scope.

    An element that is an archetype root uses its own definitions (on top of
    any template-wide legacy definitions); every other element inherits the
    scope of its nearest archetype-root ancestor.
    """
    legacy = _legacy_terms(root, language)
    scopes: dict[Element, TermScope] = {}

    # Iterative walk: OPTs can be deeply nested.
    stack: list[tuple[Element, TermScope]] = [(definition, legacy)]
    while stack:
        element, inherited = stack.pop()
        own = _own_terms(element)
        scope = inherited if own is None else {**legacy, **own}
        scopes[element] = scope
        for child in element:
            if isinstance(child.tag, str):
                stack.append((child, scope))
    return scopes
