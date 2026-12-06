"""Tests for the RM model (BMM) queries and the RM model checks of the OPT validator."""

from __future__ import annotations

from xml.etree.ElementTree import fromstring

import pytest

from oehrpy.validation.opt import OPTValidator, issue_codes
from oehrpy.validation.opt.bmm import base_type, load_rm_model
from oehrpy.validation.opt.semantic_checks import check_rm_model

NS = {"opt": "http://schemas.openehr.org/v1"}
HEAD = (
    '<template xmlns="http://schemas.openehr.org/v1" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
)


def _attribute(name: str, children: str, kind: str = "C_SINGLE_ATTRIBUTE") -> str:
    return (
        f'<attributes xsi:type="{kind}"><rm_attribute_name>{name}</rm_attribute_name>'
        f"{children}</attributes>"
    )


def _object(rm_type: str, attributes: str = "", node_id: str = "") -> str:
    return (
        f'<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>{rm_type}</rm_type_name>'
        f"<node_id>{node_id}</node_id>{attributes}</children>"
    )


def _definition(rm_type: str, attributes: str) -> object:
    return fromstring(
        f"{HEAD}<definition><rm_type_name>{rm_type}</rm_type_name>"
        f"<node_id>at0000</node_id><archetype_id><value>openEHR-EHR-CLUSTER.t.v1</value>"
        f"</archetype_id>{attributes}</definition></template>"
    )


class TestRmModel:
    def test_inherits_properties_from_ancestors(self) -> None:
        model = load_rm_model()
        element = model.properties("ELEMENT")
        assert "value" in element  # own
        assert "archetype_node_id" in element  # LOCATABLE
        assert "name" in element  # LOCATABLE

    def test_conformance_follows_ancestors(self) -> None:
        model = load_rm_model()
        assert model.conforms_to("DV_QUANTITY", "DATA_VALUE")
        assert model.conforms_to("ELEMENT", "ELEMENT")
        assert not model.conforms_to("CLUSTER", "DATA_VALUE")

    def test_container_and_mandatory_flags(self) -> None:
        props = load_rm_model().properties("CLUSTER")
        assert props["items"].is_container
        assert not props["name"].is_container
        assert props["name"].is_mandatory

    def test_functions_without_arguments_count_as_attributes(self) -> None:
        model = load_rm_model()
        assert "is_integral" in model.properties("DV_PROPORTION")
        assert "offset" in model.properties("POINT_EVENT")

    def test_interval_bounds_come_from_the_supplement(self) -> None:
        props = load_rm_model().properties("DV_INTERVAL")
        assert {"lower", "upper", "lower_included", "upper_included"} <= props.keys()

    def test_base_type_strips_generics(self) -> None:
        assert base_type("DV_INTERVAL<DV_QUANTITY>") == "DV_INTERVAL"
        assert base_type("ELEMENT") == "ELEMENT"


class TestRmModelChecks:
    def test_valid_structure_is_clean(self) -> None:
        root = _definition(
            "CLUSTER",
            _attribute("name", _object("DV_TEXT"))
            + _attribute("items", _object("ELEMENT", node_id="at0001"), "C_MULTIPLE_ATTRIBUTE"),
        )
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]

    def test_unknown_attribute_is_a_warning_with_suggestion(self) -> None:
        root = _definition("ELEMENT", _attribute("null_flavor", _object("DV_CODED_TEXT")))
        issues = check_rm_model(root, NS)  # type: ignore[arg-type]
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.UNKNOWN_RM_ATTRIBUTE
        assert issues[0]["severity"] == "warning"
        assert "null_flavour" in (issues[0]["message"] or "")
        assert issues[0]["archetype_id"] == "openEHR-EHR-CLUSTER.t.v1"

    def test_child_of_wrong_type_is_flagged(self) -> None:
        root = _definition("ELEMENT", _attribute("value", _object("CLUSTER", node_id="at0002")))
        issues = check_rm_model(root, NS)  # type: ignore[arg-type]
        assert [i["code"] for i in issues] == [issue_codes.INVALID_ATTRIBUTE_CHILD_TYPE]
        assert issues[0]["node_id"] == "at0002"

    def test_subtype_child_is_allowed(self) -> None:
        # ELEMENT.value is a DATA_VALUE; DV_QUANTITY is one of its descendants
        root = _definition("ELEMENT", _attribute("value", _object("DV_QUANTITY")))
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]

    def test_generic_child_type_uses_its_root_type(self) -> None:
        root = _definition(
            "ELEMENT", _attribute("value", _object("DV_INTERVAL&lt;DV_QUANTITY&gt;"))
        )
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]

    def test_multiple_attribute_on_single_property_is_flagged(self) -> None:
        root = _definition(
            "ELEMENT", _attribute("value", _object("DV_TEXT"), kind="C_MULTIPLE_ATTRIBUTE")
        )
        codes = [i["code"] for i in check_rm_model(root, NS)]  # type: ignore[arg-type]
        assert codes == [issue_codes.ATTRIBUTE_KIND_MISMATCH]

    def test_single_attribute_on_container_is_flagged(self) -> None:
        root = _definition("CLUSTER", _attribute("items", _object("ELEMENT")))
        codes = [i["code"] for i in check_rm_model(root, NS)]  # type: ignore[arg-type]
        assert codes == [issue_codes.ATTRIBUTE_KIND_MISMATCH]

    def test_open_generic_attribute_is_not_type_checked(self) -> None:
        # EVENT.data is the generic parameter T; any structure is allowed
        root = _definition("EVENT", _attribute("data", _object("ITEM_TREE")))
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]

    def test_unknown_owner_type_is_skipped(self) -> None:
        # INVALID_RM_TYPE already reports unknown classes
        root = _definition("NOT_AN_RM_TYPE", _attribute("anything", _object("DV_TEXT")))
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]

    def test_primitive_children_are_not_checked(self) -> None:
        root = _definition(
            "DV_TEXT",
            _attribute(
                "value",
                '<children xsi:type="C_PRIMITIVE_OBJECT"><rm_type_name>STRING</rm_type_name>'
                "<node_id/></children>",
            ),
        )
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]

    @pytest.mark.parametrize("attribute", ["is_integral", "magnitude"])
    def test_function_style_attributes_are_accepted(self, attribute: str) -> None:
        root = _definition("DV_PROPORTION", _attribute(attribute, ""))
        assert check_rm_model(root, NS) == []  # type: ignore[arg-type]


def test_fixture_has_no_model_issues() -> None:
    result = OPTValidator(check_xsd=False).validate_file("tests/fixtures/vital_signs.opt")
    model_codes = {
        issue_codes.UNKNOWN_RM_ATTRIBUTE,
        issue_codes.INVALID_ATTRIBUTE_CHILD_TYPE,
        issue_codes.ATTRIBUTE_KIND_MISMATCH,
    }
    assert not [i for i in result.issues if i.code in model_codes]
