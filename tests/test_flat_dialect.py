"""Tests for FLAT dialect conversion (EHRBase vs. Better)."""

from __future__ import annotations

import pytest

from oehrpy.serialization import FlatBuilder, apply_dialect
from oehrpy.templates.builders import VitalSignsBuilder
from oehrpy.validation.web_template import enumerate_valid_paths, parse_web_template

WEB_TEMPLATE = {
    "templateId": "t",
    "tree": {
        "id": "vitals",
        "rmType": "COMPOSITION",
        "children": [
            {
                "id": "body_temperature",
                "rmType": "OBSERVATION",
                "min": 0,
                "max": -1,
                "children": [
                    {
                        "id": "any_event",
                        "rmType": "POINT_EVENT",
                        "min": 0,
                        "max": -1,
                        "children": [
                            {"id": "temperature", "rmType": "DV_QUANTITY", "min": 0, "max": 1}
                        ],
                    }
                ],
            },
            {"id": "comment", "rmType": "DV_TEXT", "min": 0, "max": 1},
        ],
    },
}


@pytest.fixture
def parsed():
    return parse_web_template(WEB_TEMPLATE)


def test_better_indexes_repeating_nodes_and_adds_any_event(parsed) -> None:
    out = apply_dialect("vitals/body_temperature/temperature|magnitude", "better", parsed)
    assert out == "vitals/body_temperature:0/any_event:0/temperature|magnitude"


def test_better_leaves_single_occurrence_nodes_unindexed(parsed) -> None:
    assert apply_dialect("vitals/comment", "better", parsed) == "vitals/comment"


def test_ehrbase_strips_indexes_and_keeps_collapsed_event(parsed) -> None:
    out = apply_dialect(
        "vitals/body_temperature:0/any_event:0/temperature|magnitude", "ehrbase", parsed
    )
    assert out == "vitals/body_temperature/any_event/temperature|magnitude"


def test_ctx_and_unknown_paths_are_unchanged(parsed) -> None:
    assert apply_dialect("ctx/language", "better", parsed) == "ctx/language"
    assert apply_dialect("vitals/nope|x", "better", parsed) == "vitals/nope|x"


def test_unknown_dialect_rejected(parsed) -> None:
    with pytest.raises(ValueError, match="Unknown platform dialect"):
        apply_dialect("vitals/comment", "epic", parsed)


def test_flat_builder_requires_web_template_with_dialect() -> None:
    with pytest.raises(ValueError, match="web_template is required"):
        FlatBuilder(dialect="better")


def test_flat_builder_output_validates_for_better(parsed) -> None:
    builder = FlatBuilder(dialect="better", web_template=parsed)
    builder.set_quantity("vitals/body_temperature/temperature", 37.0, "°C")
    out = builder.build()
    assert "vitals/body_temperature:0/any_event:0/temperature|magnitude" in out
    valid = set(enumerate_valid_paths(parsed, "better"))
    assert "vitals/body_temperature:0/any_event:0/temperature|magnitude" in valid


def test_flat_builder_default_is_unchanged() -> None:
    builder = FlatBuilder()
    builder.set("a/b", 1)
    assert builder.build()["a/b"] == 1


def test_vital_signs_builder_default_output_unchanged() -> None:
    plain = VitalSignsBuilder(composer_name="x").add_blood_pressure(120, 80).build()
    assert any(k.startswith("vital_signs_observations/vital_signs/blood_pressure/") for k in plain)
    assert not any(":0" in k for k in plain)
