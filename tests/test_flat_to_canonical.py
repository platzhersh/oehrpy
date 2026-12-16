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


class TestReviewFixes:
    def test_item_table_rows_stay_a_list(self) -> None:
        wt = copy.deepcopy(WEB_TEMPLATE)
        wt["tree"]["children"].append(
            {
                "id": "tbl",
                "localizedName": "Tbl",
                "rmType": "ITEM_TABLE",
                "nodeId": "at0100",
                "aqlPath": "/content[x]/data[at0099]",
                "children": [
                    {
                        "id": "row",
                        "localizedName": "Row",
                        "rmType": "CLUSTER",
                        "nodeId": "at0002",
                        "aqlPath": "/content[x]/data[at0099]/rows[at0002]",
                        "children": [],
                    }
                ],
            }
        )
        flat = {**FLAT, "vital_signs/tbl/row:0|x": 1, "vital_signs/tbl/row:1|x": 2}
        comp = flat_to_canonical(flat, wt).composition
        table = comp["content"][-1]["data"]
        assert [r["archetype_node_id"] for r in table["rows"]] == ["at0002", "at0002"]

    def test_omitted_event_segment(self) -> None:
        flat = {k.replace("/any_event", ""): v for k, v in FLAT.items()}
        result = flat_to_canonical(flat, WEB_TEMPLATE)
        assert result.warnings == []
        events = result.composition["content"][0]["data"]["events"]
        assert len(events) == 1 and events[0]["archetype_node_id"] == "at0006"
        assert events[0]["data"]["items"][0]["value"]["magnitude"] == 120

    def test_large_integers_keep_precision(self) -> None:
        flat = {"c/e/x|magnitude": "9007199254740993", "c/e/x|unit": "u"}
        value = flat_to_canonical(flat).composition["content"][0]["data"]["items"][0]["value"]
        assert value["magnitude"] == 9007199254740993

    def test_setting_labels(self) -> None:
        flat = {**FLAT, "ctx/setting": "nursing home care"}
        comp = flat_to_canonical(flat, WEB_TEMPLATE).composition
        assert comp["context"]["setting"]["defining_code"]["code_string"] == "237"
        flat = {**FLAT, "ctx/setting": "dental care"}
        comp = flat_to_canonical(flat, WEB_TEMPLATE).composition
        assert comp["context"]["setting"]["defining_code"]["code_string"] == "236"

    def test_unknown_setting_warns(self) -> None:
        result = flat_to_canonical({**FLAT, "ctx/setting": "moon base"}, WEB_TEMPLATE)
        assert any("moon base" in w for w in result.warnings)

    def test_ctx_fills_incomplete_explicit_nodes(self) -> None:
        flat = {k: v for k, v in FLAT.items() if "language|code" not in k}
        flat["ctx/language"] = "en"
        comp = flat_to_canonical(flat, WEB_TEMPLATE).composition
        assert comp["language"]["code_string"] == "en"

    def test_complete_explicit_value_beats_ctx(self) -> None:
        comp = flat_to_canonical({**FLAT, "ctx/language": "de"}, WEB_TEMPLATE).composition
        assert comp["language"]["code_string"] == "en"

    def test_composer_identifiers_are_gathered(self) -> None:
        flat = {
            **{k: v for k, v in FLAT.items() if "composer" not in k},
            "ctx/composer_name": "Dr. Lee",
            "vital_signs/composer:0|id": "A",
            "vital_signs/composer:1|id": "B",
        }
        for wt in (WEB_TEMPLATE, None):
            composer = flat_to_canonical(flat, wt).composition["composer"]
            assert composer["name"] == "Dr. Lee"
            assert [i["id"] for i in composer["identifiers"]] == ["A", "B"]
            assert "external_ref" not in composer

    def test_composer_with_scheme_is_an_external_ref(self) -> None:
        flat = {
            "c/composer|id": "42",
            "c/composer|id_scheme": "HR",
            "c/composer|id_namespace": "ns",
        }
        composer = flat_to_canonical(flat).composition["composer"]
        assert composer["external_ref"]["id"]["scheme"] == "HR"

    def test_occurrence_order_ignores_key_order(self) -> None:
        flat = {
            "c/obs/any_event:1/v|magnitude": 2,
            "c/obs/any_event:0/v|magnitude": 1,
        }
        events = flat_to_canonical(flat).composition["content"][0]["data"]["events"]
        assert [e["data"]["items"][0]["value"]["magnitude"] for e in events] == [1, 2]


class TestComposerMetadata:
    def test_root_scheme_and_namespace_attach_to_composer(self) -> None:
        flat = {
            "c/composer|id": "42",
            "c/id_scheme": "HR",
            "c/id_namespace": "ns",
            "c/e/x": "ok",
        }
        result = flat_to_canonical(flat)
        composer = result.composition["composer"]
        assert composer["external_ref"]["namespace"] == "ns"
        assert composer["external_ref"]["id"]["scheme"] == "HR"
        assert [c["name"]["value"] for c in result.composition["content"]] == ["E"]

    def test_root_scheme_and_namespace_with_template(self) -> None:
        flat = {
            **FLAT,
            "vital_signs/composer|id": "42",
            "vital_signs/id_scheme": "HR",
            "vital_signs/id_namespace": "ns",
        }
        result = flat_to_canonical(flat, WEB_TEMPLATE)
        assert result.composition["composer"]["external_ref"]["id"]["scheme"] == "HR"
        assert result.warnings == []

    def test_indexed_composer_ids_stay_plain_identifiers(self) -> None:
        flat = {"c/composer:0|id": "A", "c/composer:1|id": "B", "c/e/x": 1}
        composer = flat_to_canonical(flat).composition["composer"]
        assert [i["id"] for i in composer["identifiers"]] == ["A", "B"]
        assert "external_ref" not in composer

    def test_ctx_composer_id_is_kept(self) -> None:
        flat = {
            **{k: v for k, v in FLAT.items() if "composer" not in k},
            "ctx/composer_name": "Dr. Lee",
            "ctx/composer_id": "42",
            "ctx/id_scheme": "HR",
            "ctx/id_namespace": "ns",
        }
        for wt in (WEB_TEMPLATE, None):
            composer = flat_to_canonical(flat, wt).composition["composer"]
            assert composer["name"] == "Dr. Lee"
            assert composer["external_ref"]["id"] == {
                "_type": "GENERIC_ID",
                "value": "42",
                "scheme": "HR",
            }

    def test_ctx_composer_id_without_scheme_is_an_identifier(self) -> None:
        flat = {"ctx/composer_id": "42", "c/e/x": 1}
        composer = flat_to_canonical(flat).composition["composer"]
        assert composer["identifiers"][0]["id"] == "42"
