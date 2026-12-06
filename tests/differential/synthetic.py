"""Synthetic invalid OPTs following the openEHR Platform Conformance Test Schedule.

The schedule's ``I_DEFINITION_ADL14.validate_opt()`` test set uploads a valid
OPT, an empty file, an OPT with an empty ``template_id``, OPTs with mandatory
elements removed, and OPTs with an element repeated beyond its upper bound of
1, and expects the CDR to accept only the valid one. These cases are built
from ``tests/fixtures/vital_signs.opt`` (an Ocean Template Designer export), so
they need no download.

Each case gets its own ``template_id`` and ``uid``, so cases never collide on
the server.

https://specifications.openehr.org/releases/CNF/latest/platform_test_schedule.html
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

FIXTURE = Path(__file__).parent.parent / "fixtures" / "vital_signs.opt"
BASE_TEMPLATE_ID = "IDCR - Vital Signs Encounter.v1"


@dataclass(frozen=True)
class SyntheticCase:
    """One generated OPT and what the conformance schedule expects a CDR to do."""

    name: str
    description: str
    expected: Literal["accept", "reject"]
    content: str


def _rename(xml: str, case: str) -> str:
    """Give the case its own template_id and uid."""
    template_id = f"oehrpy-differential {case}.v1"
    # The definition repeats the template_id on its archetype root; rename both.
    xml = re.sub(
        rf"(<template_id>\s*<value>){re.escape(BASE_TEMPLATE_ID)}(</value>)",
        rf"\g<1>{template_id}\g<2>",
        xml,
    )
    case_uid = uuid.uuid5(uuid.NAMESPACE_URL, f"oehrpy-differential/{case}")
    return re.sub(r"(<uid>\s*<value>)[^<]+(</value>)", rf"\g<1>{case_uid}\g<2>", xml, count=1)


def _remove_top_level(element: str) -> Callable[[str], str]:
    """Remove the template's top-level ``<element>…</element>`` (indented two spaces)."""

    def edit(xml: str) -> str:
        pattern = re.compile(
            rf"\n  <{element}>.*?\n  </{element}>|\n  <{element}>[^\n]*</{element}>", re.S
        )
        result, count = pattern.subn("", xml, count=1)
        if count != 1:
            raise ValueError(f"top-level <{element}> not found in fixture")
        return result

    return edit


def _duplicate_top_level(element: str) -> Callable[[str], str]:
    """Repeat the template's top-level ``<element>`` right after itself."""

    def edit(xml: str) -> str:
        pattern = re.compile(
            rf"\n  <{element}>.*?\n  </{element}>|\n  <{element}>[^\n]*</{element}>", re.S
        )
        match = pattern.search(xml)
        if match is None:
            raise ValueError(f"top-level <{element}> not found in fixture")
        return xml[: match.end()] + match.group(0) + xml[match.end() :]

    return edit


def _empty_template_id(xml: str) -> str:
    return re.sub(r"(\n  <template_id>\s*<value>)[^<]*(</value>)", r"\g<1>\g<2>", xml, count=1)


def _not_well_formed(xml: str) -> str:
    return xml.replace("</definition>", "</definitio>", 1)


def _wrong_namespace(xml: str) -> str:
    return xml.replace(
        'xmlns="http://schemas.openehr.org/v1"', 'xmlns="http://example.org/not-openehr"', 1
    )


def _replace_first(old: str, new: str) -> Callable[[str], str]:
    """Replace the first occurrence of ``old`` (which must exist) with ``new``."""

    def edit(xml: str) -> str:
        if old not in xml:
            raise ValueError(f"{old!r} not found in fixture")
        return xml.replace(old, new, 1)

    return edit


# (name, description, expected, edit applied after renaming)
_CASES: list[tuple[str, str, Literal["accept", "reject"], Callable[[str], str] | None]] = [
    ("valid", "Unchanged fixture (minimal valid OPT)", "accept", None),
    ("empty_template_id", "template_id/value is empty", "reject", _empty_template_id),
    (
        "missing_template_id",
        "Mandatory template_id removed",
        "reject",
        _remove_top_level("template_id"),
    ),
    ("missing_concept", "Mandatory concept removed", "reject", _remove_top_level("concept")),
    ("missing_language", "Mandatory language removed", "reject", _remove_top_level("language")),
    (
        "missing_definition",
        "Mandatory definition removed",
        "reject",
        _remove_top_level("definition"),
    ),
    (
        "duplicate_concept",
        "concept repeated beyond upper bound 1",
        "reject",
        _duplicate_top_level("concept"),
    ),
    (
        "duplicate_template_id",
        "template_id repeated beyond upper bound 1",
        "reject",
        _duplicate_top_level("template_id"),
    ),
    (
        "unknown_rm_attribute",
        "DV_TEXT constrains an attribute 'valuee' it does not have (RM model, not in the schedule)",
        "reject",
        _replace_first(
            "<rm_attribute_name>value</rm_attribute_name>",
            "<rm_attribute_name>valuee</rm_attribute_name>",
        ),
    ),
    (
        "wrong_child_type",
        "A CLUSTER under the DV_TEXT position of 'name' (RM model, not in the schedule)",
        "reject",
        _replace_first(
            "<rm_type_name>DV_TEXT</rm_type_name>", "<rm_type_name>CLUSTER</rm_type_name>"
        ),
    ),
    (
        "wrong_attribute_kind",
        "Single-valued DV_TEXT.value declared as C_MULTIPLE_ATTRIBUTE (RM model, not in the schedule)",
        "reject",
        _replace_first(
            '<attributes xsi:type="C_SINGLE_ATTRIBUTE">\n          <rm_attribute_name>value',
            '<attributes xsi:type="C_MULTIPLE_ATTRIBUTE">\n          <rm_attribute_name>value',
        ),
    ),
    (
        "inverted_range",
        "DV_QUANTITY magnitude range 300..200 (value constraint, not in the schedule)",
        "reject",
        _replace_first(
            "<lower>0</lower>\n                                    <upper>200</upper>",
            "<lower>300</lower>\n                                    <upper>200</upper>",
        ),
    ),
    ("not_well_formed", "Mismatched closing tag", "reject", _not_well_formed),
    ("wrong_namespace", "Root element not in the OPT 1.4 namespace", "reject", _wrong_namespace),
]


def build_cases(fixture: Path = FIXTURE) -> list[SyntheticCase]:
    """Generate all synthetic cases from the fixture."""
    base = fixture.read_text(encoding="utf-8")
    cases = [SyntheticCase("empty_file", "Empty file", "reject", "")]
    for name, description, expected, edit in _CASES:
        xml = _rename(base, name)
        if edit is not None:
            xml = edit(xml)
        cases.append(SyntheticCase(name, description, expected, xml))
    return cases
