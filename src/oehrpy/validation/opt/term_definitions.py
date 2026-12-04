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


def iter_term_texts(root: Element) -> Iterator[str]:
    """Yield the text of every term in any language and either form."""
    for el in root.iter():
        if _local(el.tag) == "term_definitions":
            if el.get("code"):
                text = _term_text(el)
                if text:
                    yield text
            else:
                for item in el:
                    if _local(item.tag) == "items":
                        text = _term_text(item)
                        if text:
                            yield text


def has_nested_term_definitions(root: Element) -> bool:
    """True when any ``term_definitions`` element groups codes by language (nested form)."""
    return any(
        _local(el.tag) == "term_definitions" and not el.get("code") and el.get("language")
        for el in root.iter()
    )
