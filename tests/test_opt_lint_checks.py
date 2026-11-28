"""Tests for the OPT lint checks: slot filling mismatch and duplicate names."""

from __future__ import annotations

from xml.etree.ElementTree import fromstring

from oehrpy.validation.opt import issue_codes
from oehrpy.validation.opt.structural_checks import (
    check_duplicate_constraint_names,
    check_slot_filling_mismatch,
)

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
