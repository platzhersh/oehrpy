"""Tests for the OPT lint checks: slot filling, duplicate names and cloned nodes."""

from __future__ import annotations

from xml.etree.ElementTree import fromstring

from oehrpy.validation.opt import issue_codes
from oehrpy.validation.opt.flat_impact import detect_flat_path_collisions, detect_renamed_nodes
from oehrpy.validation.opt.semantic_checks import check_code_list_terms, check_internal_refs
from oehrpy.validation.opt.structural_checks import (
    check_duplicate_constraint_names,
    check_slot_filling_mismatch,
)
from oehrpy.validation.opt.xml_checks import check_duplicate_node_ids

NS = {"opt": "http://schemas.openehr.org/v1"}
HEAD = (
    '<template xmlns="http://schemas.openehr.org/v1" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
)


def _root(body: str):
    return fromstring(f"{HEAD}{body}</template>")


def _archetype_root(rm_type: str, arch_id: str) -> str:
    return (
        f'<children xsi:type="C_ARCHETYPE_ROOT"><rm_type_name>{rm_type}</rm_type_name>'
        f"<node_id>at0000</node_id><archetype_id><value>{arch_id}</value></archetype_id>"
        "</children>"
    )


def _named_cluster(node_id: str, name: str) -> str:
    return (
        '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>CLUSTER</rm_type_name>'
        f"<node_id>{node_id}</node_id>"
        "<attributes><rm_attribute_name>name</rm_attribute_name>"
        '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>DV_TEXT</rm_type_name>'
        "<attributes><rm_attribute_name>value</rm_attribute_name>"
        f'<children xsi:type="C_STRING"><list>{name}</list></children>'
        "</attributes></children></attributes></children>"
    )


def _attr(*children: str) -> str:
    return (
        f"<attributes><rm_attribute_name>items</rm_attribute_name>{''.join(children)}</attributes>"
    )


class TestSlotFillingMismatch:
    def test_consistent_filling_is_clean(self) -> None:
        root = _root(_attr(_archetype_root("CLUSTER", "openEHR-EHR-CLUSTER.device.v1")))
        assert check_slot_filling_mismatch(root, NS) == []

    def test_rm_type_vs_archetype_id_mismatch(self) -> None:
        root = _root(_attr(_archetype_root("CLUSTER", "openEHR-EHR-EVALUATION.device.v1")))
        issues = check_slot_filling_mismatch(root, NS)
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.SLOT_FILLING_MISMATCH
        assert issues[0]["severity"] == "warning"
        assert issues[0]["archetype_id"] == "openEHR-EHR-EVALUATION.device.v1"

    def test_malformed_archetype_id_is_ignored(self) -> None:
        root = _root(_attr(_archetype_root("CLUSTER", "not-an-id")))
        assert check_slot_filling_mismatch(root, NS) == []


class TestDuplicateConstraintNames:
    def test_same_name_is_flagged(self) -> None:
        root = _root(_attr(_named_cluster("at0001", "Detail"), _named_cluster("at0002", "detail")))
        issues = check_duplicate_constraint_names(root, NS)
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.DUPLICATE_CONSTRAINT_NAME

    def test_distinct_names_are_clean(self) -> None:
        root = _root(_attr(_named_cluster("at0001", "Detail"), _named_cluster("at0002", "Other")))
        assert check_duplicate_constraint_names(root, NS) == []

    def test_same_archetype_twice_is_flagged(self) -> None:
        arch = _archetype_root("CLUSTER", "openEHR-EHR-CLUSTER.device.v1")
        issues = check_duplicate_constraint_names(_root(_attr(arch, arch)), NS)
        assert len(issues) == 1

    def test_different_archetypes_sharing_at0000_are_clean(self) -> None:
        root = _root(
            _attr(
                _archetype_root("CLUSTER", "openEHR-EHR-CLUSTER.a.v1"),
                _archetype_root("CLUSTER", "openEHR-EHR-CLUSTER.b.v1"),
            )
        )
        assert check_duplicate_constraint_names(root, NS) == []


def _element(node_id: str, name: str | None = None, rm_type: str = "ELEMENT") -> str:
    name_xml = ""
    if name is not None:
        name_xml = (
            "<attributes><rm_attribute_name>name</rm_attribute_name>"
            '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>DV_TEXT</rm_type_name>'
            "<attributes><rm_attribute_name>value</rm_attribute_name>"
            f'<children xsi:type="C_STRING"><item><list>{name}</list></item></children>'
            "</attributes></children></attributes>"
        )
    return (
        f'<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>{rm_type}</rm_type_name>'
        f"<node_id>{node_id}</node_id>{name_xml}</children>"
    )


def _coded_element(node_id: str, code: str) -> str:
    return (
        '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>ELEMENT</rm_type_name>'
        f"<node_id>{node_id}</node_id>"
        "<attributes><rm_attribute_name>name</rm_attribute_name>"
        '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>DV_CODED_TEXT</rm_type_name>'
        "<attributes><rm_attribute_name>defining_code</rm_attribute_name>"
        '<children xsi:type="C_CODE_PHRASE"><rm_type_name>CODE_PHRASE</rm_type_name>'
        "<terminology_id><value>local</value></terminology_id>"
        f"<code_list>{code}</code_list></children>"
        "</attributes></children></attributes></children>"
    )


def _cluster(node_id: str, *children: str, name: str | None = None) -> str:
    opening = _element(node_id, name, rm_type="CLUSTER").removesuffix("</children>")
    return f"{opening}{_attr(*children)}</children>"


TERMS = {
    "at0004": "Respiration",
    "at0005": "Detail",
    "at1001": "First",
    "at1002": "Second",
}


def _definition(*children: str) -> object:
    items = "".join(
        f'<items code="{code}"><items id="text">{text}</items></items>'
        for code, text in TERMS.items()
    )
    return _root(
        "<definition><rm_type_name>OBSERVATION</rm_type_name><node_id>at0000</node_id>"
        "<archetype_id><value>openEHR-EHR-OBSERVATION.test.v1</value></archetype_id>"
        f"{_attr(*children)}</definition>"
        f'<ontology><term_definitions language="en">{items}</term_definitions></ontology>'
    )


def _codes(issues: list, code: str) -> list:
    return [i for i in issues if i["code"] == code]


class TestClonedNodes:
    """Reusing an at-code is valid when name constraints tell the copies apart."""

    def test_clones_with_distinct_names_are_clean(self) -> None:
        root = _definition(_element("at0004", "Resp 1"), _element("at0004", "Resp 2"))
        assert check_duplicate_node_ids(root, NS) == []
        assert detect_flat_path_collisions(root, NS) == []
        assert check_duplicate_constraint_names(root, NS) == []

    def test_clones_with_distinct_coded_names_are_clean(self) -> None:
        root = _definition(_coded_element("at0004", "at1001"), _coded_element("at0004", "at1002"))
        assert check_duplicate_node_ids(root, NS) == []
        assert detect_flat_path_collisions(root, NS) == []

    def test_unnamed_clone_is_an_error(self) -> None:
        root = _definition(_element("at0004"), _element("at0004"))
        issues = check_duplicate_node_ids(root, NS)
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.DUPLICATE_NODE_ID
        assert issues[0]["severity"] == "error"
        assert issues[0]["archetype_id"] == "openEHR-EHR-OBSERVATION.test.v1"

    def test_renamed_clone_next_to_unnamed_original_is_clean(self) -> None:
        """The original keeps its term text ("Respiration"), the clone is renamed."""
        root = _definition(_element("at0004"), _element("at0004", "Respiration #2"))
        assert check_duplicate_node_ids(root, NS) == []

    def test_clone_named_like_the_original_term_is_an_error(self) -> None:
        root = _definition(_element("at0004"), _element("at0004", "respiration"))
        assert len(check_duplicate_node_ids(root, NS)) == 1

    def test_coded_clone_resolving_to_the_original_term_is_an_error(self) -> None:
        TERMS["at1003"] = "Respiration"
        try:
            root = _definition(_element("at0004"), _coded_element("at0004", "at1003"))
            assert len(check_duplicate_node_ids(root, NS)) == 1
        finally:
            del TERMS["at1003"]

    def test_unnamed_clone_without_term_text_is_an_error(self) -> None:
        root = _definition(_element("at0099"), _element("at0099", "Other"))
        assert len(check_duplicate_node_ids(root, NS)) == 1

    def test_clones_with_same_name_are_an_error(self) -> None:
        root = _definition(_element("at0004", "Resp"), _element("at0004", "resp"))
        assert len(check_duplicate_node_ids(root, NS)) == 1

    def test_conflicting_rm_types_are_an_error(self) -> None:
        root = _definition(_element("at0004", "A"), _element("at0004", "B", rm_type="CLUSTER"))
        issues = check_duplicate_node_ids(root, NS)
        assert len(issues) == 1
        assert "different RM types" in (issues[0]["message"] or "")

    def test_same_code_inside_cloned_clusters_is_clean(self) -> None:
        """Cloning a CLUSTER repeats its children's at-codes at different paths."""
        root = _definition(
            _cluster("at0005", _element("at0004"), name="Detail 1"),
            _cluster("at0005", _element("at0004"), name="Detail 2"),
        )
        assert check_duplicate_node_ids(root, NS) == []


class TestRenamedNodes:
    def test_text_name_constraint_is_detected(self) -> None:
        root = _definition(_element("at0004", "Breathing"))
        issues = detect_renamed_nodes(root, NS)
        assert len(_codes(issues, issue_codes.RENAMED_NODE_DETECTED)) == 1
        assert "breathing" in (issues[0]["message"] or "")

    def test_coded_name_constraint_is_detected(self) -> None:
        root = _definition(_coded_element("at0004", "at1001"))
        issues = detect_renamed_nodes(root, NS)
        assert len(issues) == 1
        assert "'first'" in (issues[0]["message"] or "")

    def test_unrenamed_node_is_clean(self) -> None:
        assert detect_renamed_nodes(_definition(_element("at0004")), NS) == []


def _coded_value(node_id: str, *codes: str, terminology: str = "local") -> str:
    code_list = "".join(f"<code_list>{c}</code_list>" for c in codes)
    return (
        '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>ELEMENT</rm_type_name>'
        f"<node_id>{node_id}</node_id>"
        "<attributes><rm_attribute_name>value</rm_attribute_name>"
        '<children xsi:type="C_COMPLEX_OBJECT"><rm_type_name>DV_CODED_TEXT</rm_type_name>'
        "<attributes><rm_attribute_name>defining_code</rm_attribute_name>"
        '<children xsi:type="C_CODE_PHRASE"><rm_type_name>CODE_PHRASE</rm_type_name>'
        f"<terminology_id><value>{terminology}</value></terminology_id>{code_list}"
        "</children></attributes></children></attributes></children>"
    )


def _internal_ref(target: str) -> str:
    return (
        '<children xsi:type="ARCHETYPE_INTERNAL_REF"><rm_type_name>ELEMENT</rm_type_name>'
        f"<node_id/><target_path>{target}</target_path></children>"
    )


class TestCodeListTerms:
    def test_defined_codes_are_clean(self) -> None:
        root = _definition(_coded_value("at0004", "at1001", "at1002"))
        assert check_code_list_terms(root, NS) == []

    def test_undefined_local_code_is_flagged(self) -> None:
        root = _definition(_coded_value("at0004", "at1001", "at9999"))
        issues = check_code_list_terms(root, NS)
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.MISSING_CODE_LIST_TERM
        assert issues[0]["severity"] == "error"
        assert issues[0]["node_id"] == "at9999"
        assert issues[0]["archetype_id"] == "openEHR-EHR-OBSERVATION.test.v1"

    def test_external_terminology_is_ignored(self) -> None:
        root = _definition(_coded_value("at0004", "12345", terminology="SNOMED-CT"))
        assert check_code_list_terms(root, NS) == []

    def test_codes_resolve_in_their_own_archetype(self) -> None:
        """A nested archetype root's codes are looked up in its own term definitions."""
        nested = (
            '<children xsi:type="C_ARCHETYPE_ROOT"><rm_type_name>CLUSTER</rm_type_name>'
            "<node_id>at0000</node_id>"
            "<archetype_id><value>openEHR-EHR-CLUSTER.inner.v1</value></archetype_id>"
            f"{_attr(_coded_value('at0001', 'at0042'))}"
            '<term_definitions code="at0042"><items id="text">Inner</items></term_definitions>'
            "</children>"
        )
        assert check_code_list_terms(_definition(nested), NS) == []


class TestInternalRefs:
    def test_resolvable_target_is_clean(self) -> None:
        root = _definition(
            _cluster("at0005", _element("at0004"), name="Detail"),
            _internal_ref("/items[at0005]/items[at0004]"),
        )
        assert check_internal_refs(root, NS) == []

    def test_target_with_name_predicate_is_clean(self) -> None:
        root = _definition(_element("at0004"), _internal_ref("/items[at0004, 'Resp 1']"))
        assert check_internal_refs(root, NS) == []

    def test_unresolvable_target_is_flagged(self) -> None:
        root = _definition(_element("at0004"), _internal_ref("/items[at0099]"))
        issues = check_internal_refs(root, NS)
        assert len(issues) == 1
        assert issues[0]["code"] == issue_codes.UNRESOLVED_INTERNAL_REF
        assert issues[0]["severity"] == "warning"
