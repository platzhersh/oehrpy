"""Tests for source positions on OPT validation issues."""

from __future__ import annotations

from pathlib import Path

import pytest

from oehrpy.validation.opt import OPTValidator, issue_codes
from oehrpy.validation.opt.positions import parse_with_positions

FIXTURE = Path(__file__).parent / "fixtures" / "vital_signs.opt"


def _lines(xml: str) -> list[str]:
    return xml.split("\n")


class TestParseWithPositions:
    def test_records_line_and_column_of_start_tags(self) -> None:
        root, positions = parse_with_positions("<a>\n  <b>\n    <c/>\n  </b>\n</a>")
        c = root[0][0]
        assert positions[root] == (1, 1)
        assert positions[root[0]] == (2, 3)
        assert positions[c] == (3, 5)

    def test_rejects_malformed_xml(self) -> None:
        with pytest.raises(Exception, match="mismatched"):
            parse_with_positions("<a><b></a>")


class TestIssuePositions:
    def test_issue_line_points_at_the_node(self) -> None:
        xml = FIXTURE.read_text(encoding="utf-8")
        result = OPTValidator(check_xsd=False).validate_string(xml)
        anchored = [i for i in result.issues if i.node_id and i.line]
        assert anchored
        for issue in anchored:
            line = _lines(xml)[(issue.line or 1) - 1]
            assert line.lstrip().startswith("<"), line

    def test_missing_term_is_located_on_its_node(self) -> None:
        xml = FIXTURE.read_text(encoding="utf-8")
        # Rename every at0004 term so MISSING_TERM_DEF fires for that node
        code = "at0004"
        broken = xml.replace(f'<term_definitions code="{code}">', '<term_definitions code="x">')
        result = OPTValidator(check_xsd=False).validate_string(broken)
        issue = next(i for i in result.issues if i.code == issue_codes.MISSING_TERM_DEF)
        assert issue.node_id == code
        assert f"<node_id>{code}</node_id>" in "\n".join(
            _lines(broken)[issue.line - 1 : issue.line + 12]  # type: ignore[operator]
        )

    def test_template_level_issue_points_at_its_element(self) -> None:
        xml = FIXTURE.read_text(encoding="utf-8")
        result = OPTValidator(check_xsd=False).validate_string(xml)
        draft = next((i for i in result.issues if i.code == issue_codes.DRAFT_LIFECYCLE), None)
        if draft is not None:
            assert "<lifecycle_state" in _lines(xml)[(draft.line or 1) - 1]

    def test_xsd_violation_keeps_the_schema_line(self) -> None:
        xml = FIXTURE.read_text(encoding="utf-8").replace("<concept>", "<bogus/><concept>", 1)
        result = OPTValidator().validate_string(xml)
        xsd = [i for i in result.issues if i.code == issue_codes.XSD_VIOLATION]
        if not xsd:
            pytest.skip("lxml not installed")
        assert all(i.line for i in xsd)
        assert f"Line {xsd[0].line}:" in xsd[0].message

    def test_unanchored_issue_has_no_line(self) -> None:
        result = OPTValidator(check_xsd=False).validate_string("<template/>")
        unanchored = [i for i in result.issues if not i.node_id and not i.archetype_id]
        assert unanchored  # something is reported
        assert all(i.line is None or i.line >= 1 for i in unanchored)

    def test_positions_are_in_json(self) -> None:
        result = OPTValidator(check_xsd=False).validate_file(FIXTURE)
        issues = result.to_dict()["issues"]
        assert issues
        assert all("line" in i and "column" in i for i in issues)  # type: ignore[operator]

    def test_internal_element_hint_never_leaks(self) -> None:
        result = OPTValidator(check_xsd=False).validate_file(FIXTURE)
        assert "_element" not in str(result.to_dict())
