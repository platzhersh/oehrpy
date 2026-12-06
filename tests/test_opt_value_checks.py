"""Tests for the value-constraint checks (ranges, ordinals, units, patterns)."""

from __future__ import annotations

from xml.etree.ElementTree import Element, fromstring

from oehrpy.validation.opt import issue_codes
from oehrpy.validation.opt.value_checks import check_value_constraints

HEAD = (
    '<template xmlns="http://schemas.openehr.org/v1" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
)


def _root(body: str) -> Element:
    return fromstring(
        f"{HEAD}<definition><rm_type_name>CLUSTER</rm_type_name><node_id>at0000</node_id>"
        f"<archetype_id><value>openEHR-EHR-CLUSTER.t.v1</value></archetype_id>{body}"
        "</definition></template>"
    )


def _interval(tag: str, lower: str, upper: str, li: str = "true", ui: str = "true") -> str:
    return (
        f"<{tag}><lower_included>{li}</lower_included><upper_included>{ui}</upper_included>"
        f"<lower_unbounded>false</lower_unbounded><upper_unbounded>false</upper_unbounded>"
        f"<lower>{lower}</lower><upper>{upper}</upper></{tag}>"
    )


def _codes(body: str) -> list[str | None]:
    return [i["code"] for i in check_value_constraints(_root(body))]


class TestRanges:
    def test_inverted_range_is_flagged(self) -> None:
        body = f'<item xsi:type="C_INTEGER">{_interval("range", "10", "0")}</item>'
        assert _codes(body) == [issue_codes.INVALID_RANGE]

    def test_valid_and_single_point_ranges_are_clean(self) -> None:
        assert _codes(f'<item xsi:type="C_INTEGER">{_interval("range", "0", "10")}</item>') == []
        assert _codes(f'<item xsi:type="C_INTEGER">{_interval("range", "5", "5")}</item>') == []

    def test_excluded_single_point_is_empty(self) -> None:
        body = f'<item xsi:type="C_REAL">{_interval("range", "5", "5", ui="false")}</item>'
        assert _codes(body) == [issue_codes.INVALID_RANGE]

    def test_unbounded_side_is_clean(self) -> None:
        body = (
            "<range><lower_unbounded>true</lower_unbounded>"
            "<upper_unbounded>false</upper_unbounded><upper>0</upper></range>"
        )
        assert _codes(body) == []

    def test_durations_are_not_compared(self) -> None:
        assert _codes(_interval("range", "P2D", "PT1H")) == []

    def test_occurrences_are_left_to_the_occurrences_check(self) -> None:
        assert _codes(_interval("occurrences", "3", "1")) == []

    def test_quantity_magnitude_is_checked(self) -> None:
        body = (
            '<children xsi:type="C_DV_QUANTITY"><list>'
            f"{_interval('magnitude', '100', '1')}<units>mm[Hg]</units></list></children>"
        )
        assert _codes(body) == [issue_codes.INVALID_RANGE]


def _ordinal(*entries: tuple[str, str]) -> str:
    items = "".join(
        f"<list><value>{v}</value><symbol><defining_code><terminology_id><value>local</value>"
        f"</terminology_id><code_string>{c}</code_string></defining_code></symbol></list>"
        for v, c in entries
    )
    return f'<children xsi:type="C_DV_ORDINAL">{items}</children>'


class TestOrdinals:
    def test_repeated_symbol_is_flagged(self) -> None:
        assert _codes(_ordinal(("0", "at0001"), ("1", "at0001"))) == [issue_codes.DUPLICATE_ORDINAL]

    def test_repeated_value_is_legal(self) -> None:
        assert _codes(_ordinal(("1", "at0001"), ("1", "at0002"))) == []


class TestUnits:
    @staticmethod
    def _quantity(*units: str) -> str:
        entries = "".join(f"<list><units>{u}</units></list>" for u in units)
        return f'<children xsi:type="C_DV_QUANTITY">{entries}</children>'

    def test_repeated_unit_is_flagged(self) -> None:
        assert _codes(self._quantity("mg", "g", "mg")) == [issue_codes.DUPLICATE_QUANTITY_UNIT]

    def test_distinct_units_are_clean(self) -> None:
        assert _codes(self._quantity("mg", "g")) == []


class TestStringPatterns:
    @staticmethod
    def _string(pattern: str) -> str:
        return f'<item xsi:type="C_STRING"><pattern>{pattern}</pattern></item>'

    def test_unbalanced_pattern_is_flagged(self) -> None:
        assert _codes(self._string("(abc")) == [issue_codes.INVALID_STRING_PATTERN]

    def test_valid_pattern_is_clean(self) -> None:
        assert _codes(self._string(r"openEHR-EHR-CLUSTER\.x(-[a-z]+)*\.v1")) == []

    def test_issue_carries_archetype_id(self) -> None:
        issue = check_value_constraints(_root(self._string("[a-")))[0]
        assert issue["archetype_id"] == "openEHR-EHR-CLUSTER.t.v1"
        assert issue["severity"] == "warning"
