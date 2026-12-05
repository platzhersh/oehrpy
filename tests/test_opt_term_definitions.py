"""Tests for reading term definitions in both OPT serialisations (OEH-163).

OPT 1.4 has one ``<term_definitions code="...">`` element per code; archetype XML nests the codes
of a language in ``<term_definitions language="...">``. EHRBase 2.33 requires the standard form
and rejects the nested one with HTTP 500, so the validator must read the standard form and warn
about the nested one.
"""

from __future__ import annotations

from xml.etree.ElementTree import fromstring

from oehrpy.validation.opt import OPTValidator, issue_codes
from oehrpy.validation.opt.term_definitions import (
    collect_term_definitions,
    has_nested_term_definitions,
    iter_term_texts,
    iter_term_texts_in_context,
)

PREFIX = """\
<?xml version="1.0" encoding="UTF-8"?>
<template xmlns="http://schemas.openehr.org/v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <language>
    <terminology_id><value>ISO_639-1</value></terminology_id>
    <code_string>en</code_string>
  </language>
  <description>
    <lifecycle_state>published</lifecycle_state>
    <details>
      <language>
        <terminology_id><value>ISO_639-1</value></terminology_id>
        <code_string>en</code_string>
      </language>
      <purpose>Test template</purpose>
    </details>
  </description>
  <template_id><value>Test Template.v1</value></template_id>
  <concept>test_template</concept>
  <definition>
    <rm_type_name>COMPOSITION</rm_type_name>
    <occurrences>
      <lower_included>true</lower_included>
      <upper_included>true</upper_included>
      <lower_unbounded>false</lower_unbounded>
      <upper_unbounded>false</upper_unbounded>
      <lower>1</lower>
      <upper>1</upper>
    </occurrences>
    <node_id>at0000</node_id>
    <archetype_id>
      <value>openEHR-EHR-COMPOSITION.encounter.v1</value>
    </archetype_id>
  </definition>
"""

STANDARD_ONTOLOGY = """\
  <ontology>
    <term_definitions code="at0000">
      <items id="text">Encounter</items>
      <items id="description">An encounter</items>
    </term_definitions>
  </ontology>
</template>
"""

# Same content with the text in a <value> child, as some serialisers write it
STANDARD_VALUE_ONTOLOGY = """\
  <ontology>
    <term_definitions code="at0000">
      <items id="text"><value>Encounter</value></items>
    </term_definitions>
  </ontology>
</template>
"""

NESTED_ONTOLOGY = """\
  <ontology>
    <term_definitions language="en">
      <items code="at0000">
        <items id="text">Encounter</items>
        <items id="description">An encounter</items>
      </items>
    </term_definitions>
  </ontology>
</template>
"""


def _codes(xml: str) -> list[str]:
    return [i.code for i in OPTValidator().validate_string(xml).issues]


class TestCollectTermDefinitions:
    def test_standard_form(self) -> None:
        root = fromstring(PREFIX + STANDARD_ONTOLOGY)
        assert collect_term_definitions(root, "en") == {"at0000": "Encounter"}

    def test_standard_form_with_value_child(self) -> None:
        root = fromstring(PREFIX + STANDARD_VALUE_ONTOLOGY)
        assert collect_term_definitions(root, "en") == {"at0000": "Encounter"}

    def test_nested_form(self) -> None:
        root = fromstring(PREFIX + NESTED_ONTOLOGY)
        assert collect_term_definitions(root, "en") == {"at0000": "Encounter"}

    def test_both_forms_give_the_same_terms(self) -> None:
        standard = collect_term_definitions(fromstring(PREFIX + STANDARD_ONTOLOGY), "en")
        nested = collect_term_definitions(fromstring(PREFIX + NESTED_ONTOLOGY), "en")
        assert standard == nested

    def test_language_attribute_must_match_when_present(self) -> None:
        xml = STANDARD_ONTOLOGY.replace('code="at0000"', 'code="at0000" language="de"')
        root = fromstring(PREFIX + xml)
        assert collect_term_definitions(root, "en") == {}
        assert collect_term_definitions(root, "de") == {"at0000": "Encounter"}

    def test_nested_form_of_another_language_is_ignored(self) -> None:
        root = fromstring(PREFIX + NESTED_ONTOLOGY.replace('language="en"', 'language="de"'))
        assert collect_term_definitions(root, "en") == {}

    def test_term_without_text_is_empty(self) -> None:
        xml = '  <ontology><term_definitions code="at0000"/></ontology>\n</template>\n'
        assert collect_term_definitions(fromstring(PREFIX + xml), "en") == {"at0000": ""}

    def test_texts_of_both_forms(self) -> None:
        assert list(iter_term_texts(fromstring(PREFIX + STANDARD_ONTOLOGY))) == ["Encounter"]
        assert list(iter_term_texts(fromstring(PREFIX + NESTED_ONTOLOGY))) == ["Encounter"]

    def test_nested_detection(self) -> None:
        assert has_nested_term_definitions(fromstring(PREFIX + NESTED_ONTOLOGY))
        assert not has_nested_term_definitions(fromstring(PREFIX + STANDARD_ONTOLOGY))


class TestValidatorReadsStandardForm:
    def test_standard_form_has_no_missing_term_def(self) -> None:
        codes = _codes(PREFIX + STANDARD_ONTOLOGY)
        assert issue_codes.MISSING_TERM_DEF not in codes
        assert issue_codes.MANDATORY_NODE_NO_NAME not in codes
        assert issue_codes.NESTED_TERM_DEFINITIONS not in codes

    def test_standard_form_is_valid(self) -> None:
        assert OPTValidator().validate_string(PREFIX + STANDARD_ONTOLOGY).is_valid

    def test_missing_term_is_still_reported_in_standard_form(self) -> None:
        xml = PREFIX + STANDARD_ONTOLOGY.replace('code="at0000"', 'code="at0099"')
        assert issue_codes.MISSING_TERM_DEF in _codes(xml)

    def test_nested_form_stays_valid_but_warns(self) -> None:
        result = OPTValidator().validate_string(PREFIX + NESTED_ONTOLOGY)
        assert result.is_valid
        warning = next(i for i in result.issues if i.code == issue_codes.NESTED_TERM_DEFINITIONS)
        assert warning.severity == "warning"
        assert "HTTP 500" in warning.message

    def test_special_characters_are_found_in_standard_form_names(self) -> None:
        xml = PREFIX + STANDARD_ONTOLOGY.replace("Encounter</items>", "Date/time</items>", 1)
        assert issue_codes.SPECIAL_CHARS_IN_NAME in _codes(xml)


TWO_ARCHETYPES_SAME_NAME = """\
<?xml version="1.0" encoding="UTF-8"?>
<template xmlns="http://schemas.openehr.org/v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <template_id><value>Test Template.v1</value></template_id>
  <concept>test_template</concept>
  <definition>
    <rm_type_name>COMPOSITION</rm_type_name>
    <node_id>at0000</node_id>
    <archetype_id><value>openEHR-EHR-COMPOSITION.encounter.v1</value></archetype_id>
    <attributes xsi:type="C_MULTIPLE_ATTRIBUTE">
      <rm_attribute_name>content</rm_attribute_name>
      <children xsi:type="C_ARCHETYPE_ROOT">
        <rm_type_name>INSTRUCTION</rm_type_name>
        <node_id>at0000</node_id>
        <archetype_id><value>openEHR-EHR-INSTRUCTION.medication_order.v3</value></archetype_id>
        <term_definitions code="at0012">
          <items id="text">Order start date/time</items>
        </term_definitions>
      </children>
      <children xsi:type="C_ARCHETYPE_ROOT">
        <rm_type_name>CLUSTER</rm_type_name>
        <node_id>at0000</node_id>
        <archetype_id><value>openEHR-EHR-CLUSTER.therapeutic_direction.v1</value></archetype_id>
        <term_definitions language="en">
          <items code="at0178"><items id="text">Order start date/time</items></items>
        </term_definitions>
      </children>
    </attributes>
    <term_definitions code="at0000">
      <items id="text">Encounter</items>
    </term_definitions>
  </definition>
</template>
"""


class TestTermContext:
    def test_terms_carry_their_archetype_and_code(self) -> None:
        terms = list(iter_term_texts_in_context(fromstring(TWO_ARCHETYPES_SAME_NAME)))
        assert [(t.text, t.code, t.archetype_id) for t in terms] == [
            (
                "Order start date/time",
                "at0012",
                "openEHR-EHR-INSTRUCTION.medication_order.v3",
            ),
            (
                "Order start date/time",
                "at0178",
                "openEHR-EHR-CLUSTER.therapeutic_direction.v1",
            ),
            ("Encounter", "at0000", "openEHR-EHR-COMPOSITION.encounter.v1"),
        ]
        # Relative to the archetype root that declares the term.
        assert [t.xpath for t in terms] == [
            "term_definitions[@code='at0012']",
            "term_definitions[@language='en']/items[@code='at0178']",
            "term_definitions[@code='at0000']",
        ]

    def test_xpaths_resolve_within_their_archetype_root(self) -> None:
        root = fromstring(TWO_ARCHETYPES_SAME_NAME)
        ns = "{http://schemas.openehr.org/v1}"
        archetype_roots = {
            el.findtext(f"{ns}archetype_id/{ns}value"): el
            for el in root.iter()
            if el.find(f"{ns}archetype_id") is not None
        }
        for term in iter_term_texts_in_context(root):
            base = archetype_roots[term.archetype_id]
            path = "/".join(ns + step for step in term.xpath.split("/"))
            assert len(base.findall(path)) == 1, term.xpath

    def test_xpath_outside_an_archetype_root_is_absolute(self) -> None:
        terms = list(iter_term_texts_in_context(fromstring(PREFIX + STANDARD_ONTOLOGY)))
        assert [t.xpath for t in terms] == ["/template/ontology/term_definitions[@code='at0000']"]

    def test_template_level_ontology_belongs_to_the_root_archetype(self) -> None:
        terms = list(iter_term_texts_in_context(fromstring(PREFIX + NESTED_ONTOLOGY)))
        assert [(t.text, t.code, t.archetype_id) for t in terms] == [
            ("Encounter", "at0000", "openEHR-EHR-COMPOSITION.encounter.v1")
        ]

    def test_special_chars_warnings_are_distinguishable(self) -> None:
        result = OPTValidator().validate_string(TWO_ARCHETYPES_SAME_NAME)
        warnings = [i for i in result.issues if i.code == issue_codes.SPECIAL_CHARS_IN_NAME]
        assert {(w.archetype_id, w.node_id) for w in warnings} == {
            ("openEHR-EHR-INSTRUCTION.medication_order.v3", "at0012"),
            ("openEHR-EHR-CLUSTER.therapeutic_direction.v1", "at0178"),
        }
        assert all(w.xpath and w.xpath.startswith("term_definitions") for w in warnings)
