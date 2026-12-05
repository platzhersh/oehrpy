"""Read the name constraint of an OPT object node.

An OPT 1.4 template renames a node (for example a cloned ELEMENT) by
constraining its RM ``name`` attribute, not with a ``<name>`` element::

    <attributes><rm_attribute_name>name</rm_attribute_name>
      <children rm_type_name=DV_TEXT>             (text name)
        <attributes><rm_attribute_name>value</rm_attribute_name>
          <children xsi:type="C_STRING"><item><list>Respiration 1</list>...

    <attributes><rm_attribute_name>name</rm_attribute_name>
      <children rm_type_name=DV_CODED_TEXT>       (coded name)
        <attributes><rm_attribute_name>defining_code</rm_attribute_name>
          <children xsi:type="C_CODE_PHRASE"><code_list>at1027</code_list>...
"""

from __future__ import annotations

from collections.abc import Iterator
from xml.etree.ElementTree import Element


def _local(tag: object) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def _child_text(element: Element, tag: str) -> str | None:
    for child in element:
        if _local(child.tag) == tag and child.text and child.text.strip():
            return child.text.strip()
    return None


def _attribute_children(obj: Element, attribute_name: str) -> Iterator[Element]:
    """Yield the object children of ``obj``'s attribute called ``attribute_name``."""
    for attr in obj:
        if _local(attr.tag) != "attributes":
            continue
        if _child_text(attr, "rm_attribute_name") != attribute_name:
            continue
        for child in attr:
            if _local(child.tag) == "children":
                yield child


def explicit_name(obj: Element) -> str | None:
    """Return the constrained text ``name/value`` of an object, if it has one."""
    for name_obj in _attribute_children(obj, "name"):
        for value_obj in _attribute_children(name_obj, "value"):
            for item in value_obj.iter():
                if _local(item.tag) == "list" and item.text and item.text.strip():
                    return item.text.strip()
    return None


def coded_name(obj: Element) -> tuple[str, tuple[str, ...]] | None:
    """Return ``(terminology_id, codes)`` of a coded name constraint, if any."""
    for name_obj in _attribute_children(obj, "name"):
        for code_obj in _attribute_children(name_obj, "defining_code"):
            codes = tuple(
                c.text.strip()
                for c in code_obj
                if _local(c.tag) == "code_list" and c.text and c.text.strip()
            )
            if not codes:
                continue
            terminology = "local"
            for child in code_obj:
                if _local(child.tag) == "terminology_id":
                    terminology = _child_text(child, "value") or terminology
            return terminology, codes
    return None


def name_key(obj: Element) -> str | None:
    """Return a comparable key for an object's name constraint, or ``None``.

    Two siblings with the same at-code are distinguishable exactly when both
    have a name key and the keys differ.
    """
    text = explicit_name(obj)
    if text is not None:
        return f"text:{text.lower()}"
    coded = coded_name(obj)
    if coded is not None:
        terminology, codes = coded
        return f"code:{terminology}::{','.join(codes)}"
    return None
