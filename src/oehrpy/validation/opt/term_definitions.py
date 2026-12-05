"""Reading term definitions from an OPT's ``ontology`` section.

Two serialisations exist in the wild:

* **Standard OPT 1.4** (what EHRBase 2.x produces and requires): one element per code, with no
  language attribute (a template has a single language)::

      <term_definitions code="at0000"><items id="text">Medication list</items></term_definitions>

* **Nested archetype style** (archetype XML from CKM, and OPTs derived from it): all codes of one
  language grouped in one element::

      <term_definitions language="en">
        <items code="at0000"><items id="text">…</items></items>
      </term_definitions>

EHRBase 2.33 rejects an upload of the nested form with an opaque HTTP 500. Both forms are read
here; :func:`has_nested_term_definitions` lets a check warn about the nested one.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import NamedTuple
from xml.etree.ElementTree import Element


def _local(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.split("}")[-1] if "}" in tag else tag


def _term_text(items_element: Element) -> str | None:
    """Text of the ``<items id="text">`` child; either ``<value>x</value>`` or direct text."""
    for sub in items_element:
        if _local(sub.tag) != "items" or sub.get("id", "") != "text":
            continue
        for val in sub:
            if _local(val.tag) == "value" and val.text:
                return val.text.strip()
        if sub.text and sub.text.strip():
            return sub.text.strip()
    return None


def iter_terms(root: Element, language: str = "en") -> Iterator[tuple[str, str]]:
    """Yield ``(code, text)`` for every term definition of ``language``, in document order.

    The text is empty when a term has no ``text`` item. In the standard form the language
    attribute is optional; when it is present it must match.
    """
    for el in root.iter():
        if _local(el.tag) != "term_definitions":
            continue
        lang_attr = el.get("language")
        code = el.get("code")
        if code:  # standard form: the element is the term
            if lang_attr in (None, language):
                yield code, _term_text(el) or ""
        elif lang_attr == language:  # nested form: the element groups the terms
            for item in el:
                if _local(item.tag) == "items" and item.get("code"):
                    yield item.get("code", ""), _term_text(item) or ""


def collect_term_definitions(root: Element, language: str = "en") -> dict[str, str]:
    """Map at-codes to their text for ``language``; the text is empty when a term has none."""
    return dict(iter_terms(root, language))


class TermText(NamedTuple):
    """A term's text with the archetype, at-code and XML location it belongs to."""

    text: str
    code: str | None
    archetype_id: str | None
    xpath: str


def _archetype_id_of(element: Element) -> str | None:
    """The ``archetype_id/value`` declared directly on ``element``, if any."""
    for child in element:
        if _local(child.tag) != "archetype_id":
            continue
        for val in child:
            if _local(val.tag) == "value" and val.text and val.text.strip():
                return val.text.strip()
    return None


def _xpath_step(element: Element, siblings: list[Element]) -> str:
    """One XPath step for ``element`` among its parent's ``siblings``, namespace-free.

    Term elements are addressed by their ``code`` (or nested-form ``language``) attribute;
    other elements get a 1-based position only when their tag repeats among the siblings.
    """
    tag = _local(element.tag)
    for attr in ("code", "language"):
        value = element.get(attr)
        if tag in ("term_definitions", "items") and value:
            return f"{tag}[@{attr}='{value}']"
    same = [sib for sib in siblings if _local(sib.tag) == tag]
    if len(same) > 1:
        return f"{tag}[{same.index(element) + 1}]"
    return tag


def _join(path: str, step: str) -> str:
    return f"{path}/{step}" if path else step


def iter_term_texts_in_context(root: Element) -> Iterator[TermText]:
    """Yield every term text in any language and either form, with its code, archetype and xpath.

    A term belongs to the nearest enclosing archetype root (the element that declares an
    ``archetype_id``). Terms outside any archetype root, such as a template-level ``ontology``,
    belong to the root archetype of the ``definition``.

    The xpath points at the term element (``term_definitions`` in the standard form, its
    ``items`` child in the nested form). Inside an archetype root it is relative to that root,
    e.g. ``term_definitions[@code='at0012']``: absolute paths through deeply nested templates
    are too long to read, and the archetype id already says which root. Outside any archetype
    root it is absolute, e.g. ``/template/ontology/term_definitions[@code='at0000']``.
    """
    default_archetype: str | None = None
    for child in root:
        if _local(child.tag) == "definition":
            default_archetype = _archetype_id_of(child)
            break

    # Iterative walk in document order: OPTs can be deeply nested.
    stack: list[tuple[Element, str | None, str]] = [
        (root, default_archetype, "/" + _local(root.tag))
    ]
    while stack:
        element, archetype, path = stack.pop()
        own_archetype = _archetype_id_of(element)
        if own_archetype:
            archetype = own_archetype
            path = ""  # paths below an archetype root are relative to it
        children = [child for child in element if isinstance(child.tag, str)]
        if _local(element.tag) == "term_definitions":
            code = element.get("code")
            if code:
                text = _term_text(element)
                if text:
                    yield TermText(text, code, archetype, path)
            else:
                for item in children:
                    if _local(item.tag) == "items":
                        text = _term_text(item)
                        if text:
                            item_path = _join(path, _xpath_step(item, children))
                            yield TermText(text, item.get("code"), archetype, item_path)
            continue
        stack.extend(
            (child, archetype, _join(path, _xpath_step(child, children)))
            for child in reversed(children)
        )


def iter_term_texts(root: Element) -> Iterator[str]:
    """Yield the text of every term in any language and either form."""
    for term in iter_term_texts_in_context(root):
        yield term.text


def has_nested_term_definitions(root: Element) -> bool:
    """True when any ``term_definitions`` element groups codes by language (nested form)."""
    return any(
        _local(el.tag) == "term_definitions" and not el.get("code") and el.get("language")
        for el in root.iter()
    )


def _own_terms(element: Element, language: str) -> dict[str, str] | None:
    """Standard-form terms declared directly on an archetype root, or None if not a root."""
    if not any(_local(child.tag) == "archetype_id" for child in element):
        return None
    terms: dict[str, str] = {}
    for child in element:
        if _local(child.tag) != "term_definitions":
            continue
        code = child.get("code")
        if code and child.get("language") in (None, language):
            terms[code] = _term_text(child) or ""
    return terms


def build_term_scopes(
    root: Element, definition: Element, language: str = "en"
) -> dict[Element, dict[str, str]]:
    """Map every element under ``definition`` to the term definitions in scope there.

    at-codes are local to an archetype: ``at0000`` of the composition and ``at0000`` of an
    embedded CLUSTER are different nodes with different names. In standard OPT 1.4 each archetype
    root (``definition`` and every ``C_ARCHETYPE_ROOT``) carries its own ``term_definitions``, so an
    element resolves codes against its nearest archetype-root ancestor. Nested-form terms carry no
    archetype scope and apply everywhere, underneath the archetype's own terms.
    """
    nested: dict[str, str] = {}
    for el in root.iter():
        if (
            _local(el.tag) == "term_definitions"
            and not el.get("code")
            and el.get("language") == language
        ):
            for item in el:
                if _local(item.tag) == "items" and item.get("code"):
                    nested[item.get("code", "")] = _term_text(item) or ""

    scopes: dict[Element, dict[str, str]] = {}
    # Iterative walk: OPTs can be deeply nested.
    stack: list[tuple[Element, dict[str, str]]] = [(definition, nested)]
    while stack:
        element, inherited = stack.pop()
        own = _own_terms(element, language)
        scope = inherited if own is None else {**nested, **own}
        scopes[element] = scope
        for child in element:
            if isinstance(child.tag, str):
                stack.append((child, scope))
    return scopes
