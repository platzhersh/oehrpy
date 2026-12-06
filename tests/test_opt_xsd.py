"""Tests for the OPT 1.4 XSD schema check."""

from __future__ import annotations

from pathlib import Path

import pytest

from oehrpy.validation.opt import OPTValidator, issue_codes, xsd_check

FIXTURE = Path(__file__).parent / "fixtures" / "vital_signs.opt"
VALID = FIXTURE.read_text(encoding="utf-8")


def _xsd_issues(xml: str, **kwargs: bool) -> list:
    result = OPTValidator(**kwargs).validate_string(xml)
    return [
        i
        for i in result.issues
        if i.code in (issue_codes.XSD_VIOLATION, issue_codes.XSD_CHECK_UNAVAILABLE)
    ]


def test_vendored_schema_loads() -> None:
    assert xsd_check.TEMPLATE_XSD.is_file()
    assert xsd_check.load_schema() is not None


def test_real_template_is_schema_valid() -> None:
    assert _xsd_issues(VALID) == []


def test_vendored_files_keep_upstream_namespace() -> None:
    """The files stay identical to upstream; the namespace swap happens in memory."""
    for xsd in xsd_check.XSD_DIR.rglob("*.xsd"):
        text = xsd.read_text(encoding="utf-8")
        assert "http://schemas.openehr.org/v1" not in text, xsd


def test_unknown_element_is_reported() -> None:
    """An element the schema does not allow at that position is reported."""
    xml = VALID.replace(
        "<pattern>.*</pattern>",
        "<pattern>.*</pattern><vendor_extension>true</vendor_extension>",
        1,
    )
    issues = _xsd_issues(xml)
    assert issues, "expected a schema violation"
    issue = issues[0]
    assert issue.code == issue_codes.XSD_VIOLATION
    assert issue.severity == "warning"
    assert "vendor_extension" in issue.message
    assert issue.message.startswith("Line ")
    assert "{http://schemas.openehr.org/v1}" not in issue.message
    assert issue.xpath is not None
    assert issue.xpath.startswith("/template/definition/")
    assert "*" not in issue.xpath


def test_legacy_match_negated_on_attribute_is_accepted() -> None:
    """Upstream allows the legacy ``match_negated`` (fixed false) that some tools still write."""
    xml = VALID.replace(
        "</existence>\n      <children",
        "</existence>\n      <match_negated>false</match_negated>\n      <children",
        1,
    )
    assert "<match_negated>" in xml
    assert _xsd_issues(xml) == []


def test_missing_required_element_is_reported() -> None:
    start = VALID.index("<concept>")
    end = VALID.index("</concept>") + len("</concept>")
    issues = _xsd_issues(VALID[:start] + VALID[end:])
    assert any("concept" in i.message for i in issues)


def test_schema_violation_does_not_invalidate_template() -> None:
    xml = VALID.replace("<pattern>.*</pattern>", "<pattern>.*</pattern><bogus>1</bogus>", 1)
    result = OPTValidator().validate_string(xml)
    assert any(i.code == issue_codes.XSD_VIOLATION for i in result.issues)
    assert result.is_valid


def test_check_can_be_disabled() -> None:
    xml = VALID.replace("<pattern>.*</pattern>", "<pattern>.*</pattern><bogus>1</bogus>", 1)
    assert _xsd_issues(xml, check_xsd=False) == []


def test_other_namespace_is_skipped() -> None:
    xml = VALID.replace("http://schemas.openehr.org/v1", "http://example.org/other", 1)
    assert _xsd_issues(xml) == []


def test_issue_count_is_capped() -> None:
    xml = VALID.replace("<pattern>.*</pattern>", "<pattern>.*</pattern><bogus>1</bogus>")
    issues = xsd_check.check_xsd(xml.encode("utf-8"))
    assert len(issues) <= xsd_check.MAX_XSD_ISSUES + 1


def test_missing_lxml_gives_one_info(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(xsd_check, "lxml_available", lambda: False)
    issues = xsd_check.check_xsd(VALID.encode("utf-8"))
    assert len(issues) == 1
    assert issues[0]["code"] == issue_codes.XSD_CHECK_UNAVAILABLE
    assert issues[0]["severity"] == "info"
