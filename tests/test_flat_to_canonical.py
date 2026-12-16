"""Tests for FLAT -> Canonical conversion (Web Template-driven and best-effort)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from oehrpy.serialization import flat_to_canonical

BP = "openEHR-EHR-OBSERVATION.blood_pressure.v2"
PULSE = "openEHR-EHR-OBSERVATION.pulse.v2"


def _qty(node_id: str, label: str, path: str, unit: str, at: str) -> dict[str, Any]:
    return {
        "id": node_id,
        "localizedName": label,
        "rmType": "DV_QUANTITY",
        "nodeId": at,
        "aqlPath": path,
        "inputs": [
            {"suffix": "magnitude", "type": "DECIMAL"},
            {"suffix": "unit", "type": "CODED_TEXT", "list": [{"value": unit, "label": unit}]},
        ],
    }


WEB_TEMPLATE: dict[str, Any] = {
    "templateId": "Vital Signs",
    "tree": {
        "id": "vital_signs",
        "localizedName": "Vital Signs",
        "rmType": "COMPOSITION",
        "nodeId": "openEHR-EHR-COMPOSITION.encounter.v1",
        "aqlPath": "",
        "children": [
            {"id": "language", "rmType": "CODE_PHRASE", "aqlPath": "/language"},
            {"id": "territory", "rmType": "CODE_PHRASE", "aqlPath": "/territory"},
            {"id": "composer", "rmType": "PARTY_PROXY", "aqlPath": "/composer"},
            {
                "id": "context",
                "rmType": "EVENT_CONTEXT",
                "aqlPath": "/context",
                "children": [
                    {"id": "start_time", "rmType": "DV_DATE_TIME", "aqlPath": "/context/start_time"}
                ],
            },
            {
                "id": "blood_pressure",
                "localizedName": "Blood pressure",
                "rmType": "OBSERVATION",
                "nodeId": BP,
                "aqlPath": f"/content[{BP}]",
                "children": [
                    {
                        "id": "any_event",
                        "localizedName": "Any event",
                        "rmType": "POINT_EVENT",
                        "nodeId": "at0006",
                        "aqlPath": f"/content[{BP}]/data[at0001]/events[at0006]",
                        "children": [
                            _qty(
                                "systolic",
                                "Systolic",
                                f"/content[{BP}]/data[at0001]/events[at0006]/data[at0003]/items[at0004]/value",
                                "mm[Hg]",
                                "at0004",
                            ),
                            _qty(
                                "diastolic",
                                "Diastolic",
                                f"/content[{BP}]/data[at0001]/events[at0006]/data[at0003]/items[at0005]/value",
                                "mm[Hg]",
                                "at0005",
                            ),
                        ],
                    }
                ],
            },
            {
                "id": "pulse",
                "localizedName": "Pulse",
                "rmType": "OBSERVATION",
                "nodeId": PULSE,
                "aqlPath": f"/content[{PULSE}]",
                "children": [
                    {
                        "id": "any_event",
                        "localizedName": "Any event",
                        "rmType": "POINT_EVENT",
                        "nodeId": "at0010",
                        "aqlPath": f"/content[{PULSE}]/data[at0002]/events[at0010]",
                        "children": [
                            _qty(
                                "rate",
                                "Rate",
                                f"/content[{PULSE}]/data[at0002]/events[at0010]/data[at0001]/items[at0004]/value",
                                "/min",
                                "at0004",
                            )
                        ],
                    }
                ],
            },
        ],
    },
}

FLAT: dict[str, Any] = {
    "vital_signs/language|code": "en",
    "vital_signs/language|terminology": "ISO_639-1",
    "vital_signs/territory|code": "CH",
    "vital_signs/territory|terminology": "ISO_3166-1",
    "vital_signs/composer|name": "Dr. Chregi",
    "vital_signs/context/start_time": "2026-03-13T10:00:00Z",
    "vital_signs/blood_pressure/any_event/systolic|magnitude": 120,
    "vital_signs/blood_pressure/any_event/systolic|unit": "mm[Hg]",
    "vital_signs/blood_pressure/any_event/diastolic|magnitude": 80,
    "vital_signs/blood_pressure/any_event/diastolic|unit": "mm[Hg]",
    "vital_signs/pulse/any_event/rate|magnitude": 72,
    "vital_signs/pulse/any_event/rate|unit": "/min",
}


class TestWithWebTemplate:
    def test_builds_exact_composition(self) -> None:
        result = flat_to_canonical(FLAT, WEB_TEMPLATE)
        comp = result.composition

        assert result.exact is True
        assert result.warnings == []
        assert comp["_type"] == "COMPOSITION"
        assert comp["archetype_node_id"] == "openEHR-EHR-COMPOSITION.encounter.v1"
        assert comp["archetype_details"]["template_id"]["value"] == "Vital Signs"
        assert comp["language"]["code_string"] == "en"
        assert comp["territory"]["terminology_id"]["value"] == "ISO_3166-1"
        assert comp["composer"] == {"_type": "PARTY_IDENTIFIED", "name": "Dr. Chregi"}
        assert comp["context"]["start_time"]["value"] == "2026-03-13T10:00:00Z"
        assert comp["category"]["defining_code"]["code_string"] == "433"

    def test_observation_layout_follows_aql_path(self) -> None:
        comp = flat_to_canonical(FLAT, WEB_TEMPLATE).composition
        bp, pulse = comp["content"]

        assert bp["_type"] == "OBSERVATION"
        assert bp["archetype_node_id"] == BP
        history = bp["data"]
        assert history["_type"] == "HISTORY"
        assert history["archetype_node_id"] == "at0001"
        (event,) = history["events"]
        assert event["_type"] == "POINT_EVENT"
        assert event["archetype_node_id"] == "at0006"
        tree = event["data"]
        assert tree["_type"] == "ITEM_TREE"
        assert tree["archetype_node_id"] == "at0003"
        systolic, diastolic = tree["items"]
        assert systolic["_type"] == "ELEMENT"
        assert systolic["archetype_node_id"] == "at0004"
        assert systolic["value"] == {"_type": "DV_QUANTITY", "magnitude": 120, "units": "mm[Hg]"}
        assert diastolic["value"]["magnitude"] == 80
        assert pulse["data"]["events"][0]["data"]["items"][0]["value"]["units"] == "/min"

    def test_repeated_instances(self) -> None:
        flat = dict(FLAT)
        flat["vital_signs/blood_pressure:1/any_event:0/systolic|magnitude"] = 130
        comp = flat_to_canonical(flat, WEB_TEMPLATE).composition
        assert len(comp["content"]) == 3

    def test_unit_defaults_from_single_entry_template_list(self) -> None:
        flat = {k: v for k, v in FLAT.items() if not k.endswith("systolic|unit")}
        comp = flat_to_canonical(flat, WEB_TEMPLATE).composition
        items = comp["content"][0]["data"]["events"][0]["data"]["items"]
        assert items[0]["value"]["units"] == "mm[Hg]"

    def test_unmatched_keys_are_reported(self) -> None:
        flat = dict(FLAT)
        flat["vital_signs/bogus/x"] = 1
        result = flat_to_canonical(flat, WEB_TEMPLATE)
        assert any(
            "did not match the Web Template: vital_signs/bogus/x" in w for w in result.warnings
        )

    def test_ctx_keys_fill_gaps(self) -> None:
        flat = {k: v for k, v in FLAT.items() if "language" not in k and "start_time" not in k}
        flat.update(
            {"ctx/language": "de", "ctx/time": "2026-01-01T00:00:00Z", "ctx/setting": "home"}
        )
        comp = flat_to_canonical(flat, WEB_TEMPLATE).composition
        assert comp["language"]["code_string"] == "de"
        assert comp["context"]["start_time"]["value"] == "2026-01-01T00:00:00Z"
        assert comp["context"]["setting"]["defining_code"]["code_string"] == "225"

    def test_missing_start_time_warns(self) -> None:
        flat = {k: v for k, v in FLAT.items() if "start_time" not in k}
        result = flat_to_canonical(flat, WEB_TEMPLATE)
        assert any("start_time" in w for w in result.warnings)

    def test_accepts_web_template_wrapper(self) -> None:
        wrapped = {"webTemplate": copy.deepcopy(WEB_TEMPLATE)}
        assert flat_to_canonical(FLAT, wrapped).exact is True

    def test_rejects_non_web_template(self) -> None:
        with pytest.raises(ValueError, match="Web Template"):
            flat_to_canonical(FLAT, {"a": 1})

    def test_coded_text_label_comes_from_template(self) -> None:
        wt = copy.deepcopy(WEB_TEMPLATE)
        wt["tree"]["children"].append(
            {
                "id": "position",
                "localizedName": "Position",
                "rmType": "DV_CODED_TEXT",
                "nodeId": "at0007",
                "aqlPath": "/content[x]/items[at0007]/value",
                "inputs": [
                    {
                        "suffix": "code",
                        "type": "CODED_TEXT",
                        "terminology": "local",
                        "list": [{"value": "at0008", "label": "Sitting"}],
                    }
                ],
            }
        )
        flat = {**FLAT, "vital_signs/position|code": "at0008"}
        comp = flat_to_canonical(flat, wt).composition
        element = (
            comp["content"][-1]["items"][0]
            if "items" in comp["content"][-1]
            else comp["content"][-1]
        )
        assert element["value"]["value"] == "Sitting"


class TestBestEffort:
    def test_guesses_types_from_suffixes(self) -> None:
        result = flat_to_canonical(FLAT)
        comp = result.composition

        assert result.exact is False
        assert any("Best-effort" in w for w in result.warnings)
        assert comp["name"]["value"] == "Vital signs"
        assert comp["language"]["code_string"] == "en"
        assert comp["context"]["start_time"]["_type"] == "DV_DATE_TIME"
        bp, pulse = comp["content"]
        assert bp["_type"] == "OBSERVATION"
        assert bp["name"]["value"] == "Blood pressure"
        items = bp["data"]["events"][0]["data"]["items"]
        assert [i["name"]["value"] for i in items] == ["Systolic", "Diastolic"]
        assert items[0]["value"] == {"_type": "DV_QUANTITY", "magnitude": 120, "units": "mm[Hg]"}
        assert pulse["data"]["events"][0]["data"]["items"][0]["value"]["units"] == "/min"

    def test_has_no_archetype_node_ids(self) -> None:
        comp = flat_to_canonical(FLAT).composition
        assert "archetype_node_id" not in comp
        assert "archetype_node_id" not in comp["content"][0]

    @pytest.mark.parametrize(
        ("attrs", "expected"),
        [
            ({"x|code": "at1", "x|value": "A", "x|terminology": "local"}, "DV_CODED_TEXT"),
            ({"x|numerator": 1, "x|denominator": 2}, "DV_PROPORTION"),
            ({"x|ordinal": 1, "x|code": "at1", "x|value": "A"}, "DV_ORDINAL"),
            ({"x": True}, "DV_BOOLEAN"),
            ({"x": "2026-01-01T10:00:00Z"}, "DV_DATE_TIME"),
            ({"x": "2026-01-01"}, "DV_DATE"),
            ({"x": "PT5M"}, "DV_DURATION"),
            ({"x": "hello"}, "DV_TEXT"),
            ({"x": 3}, "DV_COUNT"),
            ({"x|value": "txt"}, "DV_TEXT"),
        ],
    )
    def test_type_guessing(self, attrs: dict[str, Any], expected: str) -> None:
        flat = {f"comp/entry/{k}": v for k, v in attrs.items()}
        comp = flat_to_canonical(flat).composition
        value = comp["content"][0]["data"]["items"][0]["value"]
        assert value["_type"] == expected

    def test_empty_input(self) -> None:
        result = flat_to_canonical({})
        assert result.composition == {}
        assert result.warnings == ["No FLAT paths found"]

    def test_nested_values_and_reserved_keys_are_ignored(self) -> None:
        flat = {"c/a": 1, "c/nested": {"x": 1}, "c/__proto__/x": 1}
        result = flat_to_canonical(flat)
        assert result.warnings[0] == "1 key with nested values ignored"
        assert "__proto__" not in str(result.composition)
