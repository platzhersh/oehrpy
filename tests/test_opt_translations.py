"""Tests for the translation completeness check."""

from __future__ import annotations

from xml.etree.ElementTree import Element, fromstring

from oehrpy.validation.opt import OPTValidator, issue_codes
from oehrpy.validation.opt.language_checks import check_translations

HEAD = '<template xmlns="http://schemas.openehr.org/v1">'


def _term(code: str, text: str, lang: str | None = None) -> str:
    attr = f' language="{lang}"' if lang else ""
    return (
        f'<term_definitions code="{code}"{attr}><items id="text">{text}</items></term_definitions>'
    )


def _archetype(terms: str, arch_id: str = "openEHR-EHR-CLUSTER.t.v1") -> Element:
    return fromstring(
        f"{HEAD}<definition><archetype_id><value>{arch_id}</value></archetype_id>"
        f"{terms}</definition></template>"
    )


class TestStandardForm:
    def test_complete_translation_is_clean(self) -> None:
        root = _archetype(
            _term("at0000", "Root")
            + _term("at0001", "Item")
            + _term("at0000", "Wurzel", "de")
            + _term("at0001", "Eintrag", "de")
        )
        assert check_translations(root, "en") == []

    def test_missing_code_is_reported_per_language(self) -> None:
        root = _archetype(
            _term("at0000", "Root") + _term("at0001", "Item") + _term("at0000", "Wurzel", "de")
        )
        issues = check_translations(root, "en")
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.MISSING_TRANSLATION
        assert issues[0]["severity"] == "warning"
        assert issues[0]["node_id"] == "at0001"
        assert issues[0]["archetype_id"] == "openEHR-EHR-CLUSTER.t.v1"
        assert "'de'" in (issues[0]["message"] or "")

    def test_single_language_template_is_clean(self) -> None:
        assert check_translations(_archetype(_term("at0000", "Root")), "en") == []

    def test_extra_translated_codes_are_not_reported(self) -> None:
        root = _archetype(
            _term("at0000", "Root")
            + _term("at0009", "Extra", "de")
            + _term("at0000", "Wurzel", "de")
        )
        assert check_translations(root, "en") == []

    def test_languages_are_compared_per_archetype(self) -> None:
        a = _term("at0000", "A") + _term("at0001", "A1") + _term("at0000", "Ad", "de")
        root = fromstring(
            f"{HEAD}<definition><archetype_id><value>x.v1</value></archetype_id>"
            f"{_term('at0000', 'R')}{_term('at0000', 'Rd', 'de')}"
            f"<attributes><children><archetype_id><value>y.v1</value></archetype_id>{a}"
            "</children></attributes></definition></template>"
        )
        issues = check_translations(root, "en")
        assert [i["archetype_id"] for i in issues] == ["y.v1"]


class TestNestedForm:
    @staticmethod
    def _nested(lang: str, *codes: str) -> str:
        items = "".join(f'<items code="{c}"><items id="text">t</items></items>' for c in codes)
        return f'<term_definitions language="{lang}">{items}</term_definitions>'

    def test_missing_code_in_second_language(self) -> None:
        root = fromstring(
            f"{HEAD}<ontology>{self._nested('en', 'at0000', 'at0001')}"
            f"{self._nested('sl', 'at0000')}</ontology></template>"
        )
        issues = check_translations(root, "en")
        assert [i["code"] for i in issues] == [issue_codes.MISSING_TRANSLATION]
        assert issues[0]["archetype_id"] is None

    def test_complete_nested_is_clean(self) -> None:
        root = fromstring(
            f"{HEAD}<ontology>{self._nested('en', 'at0000')}{self._nested('sl', 'at0000')}"
            "</ontology></template>"
        )
        assert check_translations(root, "en") == []


def test_long_code_lists_are_truncated() -> None:
    codes = "".join(_term(f"at{i:04d}", "x") for i in range(20))
    issue = check_translations(_archetype(codes + _term("at0000", "x", "de")), "en")[0]
    assert "and 11 more" in (issue["message"] or "")


def test_fixture_has_no_translation_issues() -> None:
    result = OPTValidator(check_xsd=False).validate_file("tests/fixtures/vital_signs.opt")
    assert not [i for i in result.issues if i.code == issue_codes.MISSING_TRANSLATION]
