"""Tests for the FLAT <-> STRUCTURED serializer (OEH-142)."""

from __future__ import annotations

from typing import Any

import pytest

from oehrpy.serialization import from_structured, to_structured

# Vital Signs example in the Better (indexed) FLAT style.
VITAL_SIGNS_INDEXED: dict[str, Any] = {
    "ctx/language": "en",
    "ctx/territory": "GB",
    "ctx/composer_name": "Dr. Smith",
    "ctx/health_care_facility|name": "Clinic",
    "vital_signs:0/body_temperature:0/any_event:0/time": "2020-01-01T10:00:00Z",
    "vital_signs:0/body_temperature:0/any_event:0/temperature|magnitude": 37.2,
    "vital_signs:0/body_temperature:0/any_event:0/temperature|unit": "°C",
    "vital_signs:0/body_temperature:0/any_event:1/time": "2020-01-01T11:00:00Z",
    "vital_signs:0/body_temperature:0/any_event:1/temperature|magnitude": 37.8,
    "vital_signs:0/body_temperature:0/any_event:1/temperature|unit": "°C",
    "vital_signs:0/blood_pressure:0/any_event:0/systolic|magnitude": 120,
    "vital_signs:0/blood_pressure:0/any_event:0/systolic|unit": "mm[Hg]",
    "vital_signs:0/blood_pressure:0/language|code": "en",
    "vital_signs:0/blood_pressure:0/language|terminology": "ISO_639-1",
}

VITAL_SIGNS_STRUCTURED: dict[str, Any] = {
    "ctx": {
        "language": "en",
        "territory": "GB",
        "composer_name": "Dr. Smith",
        "health_care_facility|name": "Clinic",
    },
    "vital_signs": [
        {
            "body_temperature": [
                {
                    "any_event": [
                        {
                            "time": ["2020-01-01T10:00:00Z"],
                            "temperature": [{"|magnitude": 37.2, "|unit": "°C"}],
                        },
                        {
                            "time": ["2020-01-01T11:00:00Z"],
                            "temperature": [{"|magnitude": 37.8, "|unit": "°C"}],
                        },
                    ]
                }
            ],
            "blood_pressure": [
                {
                    "any_event": [{"systolic": [{"|magnitude": 120, "|unit": "mm[Hg]"}]}],
                    "language": [{"|code": "en", "|terminology": "ISO_639-1"}],
                }
            ],
        }
    ],
}


class TestToStructured:
    def test_vital_signs_indexed(self) -> None:
        assert to_structured(VITAL_SIGNS_INDEXED) == VITAL_SIGNS_STRUCTURED

    def test_unindexed_flat_gives_same_result(self) -> None:
        flat = {
            "vs/bt/any_event/t|magnitude": 1,
            "vs/bt/any_event/t|unit": "C",
        }
        assert to_structured(flat) == {
            "vs": [{"bt": [{"any_event": [{"t": [{"|magnitude": 1, "|unit": "C"}]}]}]}]
        }

    def test_every_node_is_an_array(self) -> None:
        structured = to_structured({"a/b/c": 1})
        assert structured == {"a": [{"b": [{"c": [1]}]}]}

    def test_ctx_is_plain_object(self) -> None:
        assert to_structured({"ctx/language": "en"}) == {"ctx": {"language": "en"}}

    def test_value_and_attribute_on_same_node(self) -> None:
        assert to_structured({"a/n": "x", "a/n|code": "c"}) == {
            "a": [{"n": [{"": "x", "|code": "c"}]}]
        }
        # order independent
        assert to_structured({"a/n|code": "c", "a/n": "x"}) == {
            "a": [{"n": [{"": "x", "|code": "c"}]}]
        }

    def test_value_and_children_on_same_node(self) -> None:
        assert to_structured({"a": "x", "a/b": 1}) == {"a": [{"": "x", "b": [1]}]}

    def test_index_gap_is_preserved(self) -> None:
        assert to_structured({"a:0": 1, "a:2": 3}) == {"a": [1, None, 3]}

    def test_duplicate_slot_raises(self) -> None:
        with pytest.raises(ValueError, match="Duplicate"):
            to_structured({"a/b": 1, "a:0/b:0": 2})


class TestFromStructured:
    def test_vital_signs_indexed_style(self) -> None:
        flat = from_structured(VITAL_SIGNS_STRUCTURED, flat_style="indexed")
        assert flat == VITAL_SIGNS_INDEXED

    def test_unindexed_style_drops_single_item_indexes(self) -> None:
        flat = from_structured(VITAL_SIGNS_STRUCTURED, flat_style="unindexed")
        assert "vital_signs/blood_pressure/any_event/systolic|magnitude" in flat
        # repeated items keep their indexes
        assert "vital_signs/body_temperature/any_event:1/temperature|magnitude" in flat
        assert "vital_signs/body_temperature/any_event:0/temperature|magnitude" in flat
        assert not any("vital_signs:0" in k for k in flat)

    def test_default_style_is_unindexed(self) -> None:
        assert from_structured({"a": [{"b": [1]}]}) == {"a/b": 1}

    def test_non_array_node_raises(self) -> None:
        with pytest.raises(ValueError, match="must be an array"):
            from_structured({"a": {"b": [1]}})

    def test_sparse_positions_keep_index(self) -> None:
        assert from_structured({"a": [1, None, 3]}) == {"a:0": 1, "a:2": 3}
        assert from_structured({"a": [None, 1]}) == {"a:1": 1}


class TestRoundTrip:
    def test_indexed_flat_round_trip(self) -> None:
        assert from_structured(to_structured(VITAL_SIGNS_INDEXED), "indexed") == VITAL_SIGNS_INDEXED

    def test_structured_round_trip(self) -> None:
        for style in ("indexed", "unindexed"):
            flat = from_structured(VITAL_SIGNS_STRUCTURED, flat_style=style)  # type: ignore[arg-type]
            assert to_structured(flat) == VITAL_SIGNS_STRUCTURED

    def test_unindexed_flat_round_trip(self) -> None:
        flat = from_structured(VITAL_SIGNS_STRUCTURED, "unindexed")
        assert from_structured(to_structured(flat), "unindexed") == flat

    def test_mixed_value_node_round_trip(self) -> None:
        flat = {"a:0/n": "x", "a:0/n|code": "c", "a:0/m": 1}
        assert from_structured(to_structured(flat), "indexed") == flat


class TestNullValues:
    def test_explicit_none_survives_round_trip(self) -> None:
        structured = to_structured({"a": None, "b/c": None})
        assert structured == {"a": [{"": None}], "b": [{"c": [{"": None}]}]}
        assert from_structured(structured) == {"a": None, "b/c": None}

    def test_none_does_not_collide_with_padding(self) -> None:
        flat = {"a:0": None, "a:2": 1}
        assert from_structured(to_structured(flat)) == flat
