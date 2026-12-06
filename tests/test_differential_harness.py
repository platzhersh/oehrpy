"""Offline tests for the EHRBase differential harness (no CDR, no network)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from oehrpy.validation.opt import issue_codes
from tests.differential.corpus import MANIFEST, fetch_corpus, load_manifest
from tests.differential.run import (
    CaseResult,
    EHRBase,
    classify,
    make_validator,
    render_markdown,
    run_case,
    template_id_of,
)
from tests.differential.synthetic import build_cases


class TestClassify:
    @pytest.mark.parametrize(
        ("oehrpy_rejects", "ehrbase_accepts", "outcome"),
        [
            (False, True, "agree_accept"),
            (True, False, "agree_reject"),
            (True, True, "false_positive"),
            (False, False, "false_negative"),
        ],
    )
    def test_outcomes(self, oehrpy_rejects: bool, ehrbase_accepts: bool, outcome: str) -> None:
        assert classify(oehrpy_rejects, ehrbase_accepts) == outcome


class TestSyntheticCases:
    cases = {c.name: c for c in build_cases()}

    def test_only_the_valid_case_is_expected_to_pass(self) -> None:
        assert [c.name for c in self.cases.values() if c.expected == "accept"] == ["valid"]

    def test_every_case_has_its_own_template_id(self) -> None:
        ids = [template_id_of(c.content.encode()) for c in self.cases.values()]
        named = [i for i in ids if i]
        assert len(named) == len(set(named))
        assert all(i.startswith("oehrpy-differential ") for i in named)

    def test_valid_case_passes_the_validator(self) -> None:
        result = make_validator(False)[0].validate_string(self.cases["valid"].content)
        assert result.is_valid

    @pytest.mark.parametrize(
        ("case", "code"),
        [
            ("empty_template_id", issue_codes.MISSING_TEMPLATE_ID),
            ("missing_template_id", issue_codes.MISSING_TEMPLATE_ID),
            ("missing_concept", issue_codes.MISSING_CONCEPT),
            ("missing_language", issue_codes.MISSING_LANGUAGE),
            ("not_well_formed", issue_codes.XML_INVALID),
            ("wrong_namespace", issue_codes.XML_WRONG_NAMESPACE),
        ],
    )
    def test_invalid_cases_are_built_as_described(self, case: str, code: str) -> None:
        result = make_validator(False)[0].validate_string(self.cases[case].content)
        assert code in {i.code for i in result.issues}

    def test_duplicate_cases_repeat_the_element(self) -> None:
        assert self.cases["duplicate_concept"].content.count("<concept>") == 2
        assert self.cases["duplicate_template_id"].content.count("\n  <template_id>") == 2

    def test_missing_definition_has_no_definition(self) -> None:
        assert "<definition>" not in self.cases["missing_definition"].content

    def test_empty_file_is_empty(self) -> None:
        assert self.cases["empty_file"].content == ""


class TestManifest:
    def test_manifest_is_pinned_and_complete(self) -> None:
        commit, files = load_manifest()
        assert len(commit) == 40
        assert files
        assert all(len(f.sha256) == 64 and f.path.endswith(".opt") for f in files)
        assert len({f.name for f in files}) == len(files)

    def test_fetch_checks_hashes(self, tmp_path: Path) -> None:
        good, bad = b"<template/>", b"tampered"
        manifest = tmp_path / "manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "commit": "a" * 40,
                    "files": [
                        {"path": "x/a.opt", "sha256": hashlib.sha256(good).hexdigest(), "size": 11}
                    ],
                }
            )
        )

        def serve(body: bytes) -> httpx.Client:
            return httpx.Client(
                transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))
            )

        paths = fetch_corpus(manifest, tmp_path / "cache", client=serve(good))
        assert paths[0].read_bytes() == good

        (tmp_path / "cache" / ("a" * 12) / "a.opt").write_bytes(bad)
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            fetch_corpus(manifest, tmp_path / "cache", client=serve(bad))

    def test_real_manifest_file_exists(self) -> None:
        assert MANIFEST.is_file()


def test_template_id_of_broken_xml() -> None:
    xml = b"<template><template_id>\n <value>My T.v1</value></template_id><definition>"
    assert template_id_of(xml) == "My T.v1"
    assert template_id_of(b"") is None


def test_markdown_lists_disagreements() -> None:
    results = [
        CaseResult("a.opt", "corpus", "false_positive", ["DUPLICATE_NODE_ID"], 201, ""),
        CaseResult("b.opt", "corpus", "agree_accept", [], 201, ""),
        CaseResult("valid", "synthetic", "agree_accept", [], 201, "", expected="accept"),
    ]
    meta = {
        "date": "2026-12-05",
        "oehrpy_version": "x",
        "xsd_check": "on",
        "ehrbase_version": "2.26.0",
        "corpus": "test",
    }
    md = render_markdown(meta, results)
    assert "| false_positive | 1 |" in md
    assert "`a.opt`" in md and "DUPLICATE_NODE_ID" in md
    assert "| valid | accept | accept | - |" in md


def _fake_ehrbase(status: int, body: str = "") -> EHRBase:
    ehrbase = EHRBase("http://cdr.test/ehrbase", "u", "p", "a", "ap")
    ehrbase.http = httpx.Client(
        base_url="http://cdr.test/ehrbase",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(status if request.method == "POST" else 404, text=body)
        ),
    )
    return ehrbase


def test_conflict_is_inconclusive() -> None:
    """A 409 means the ID was already stored; it says nothing about the template."""
    case = next(c for c in build_cases() if c.name == "valid")
    validator, _ = make_validator(False)
    result = run_case(
        _fake_ehrbase(409, '{"message":"already exists"}'),
        validator,
        case.name,
        "synthetic",
        case.content.encode(),
    )
    assert result.outcome == "inconclusive"


def test_not_acceptable_aborts_the_run() -> None:
    case = next(c for c in build_cases() if c.name == "valid")
    validator, _ = make_validator(False)
    with pytest.raises(RuntimeError, match="Accept header"):
        run_case(_fake_ehrbase(406), validator, case.name, "synthetic", case.content.encode())
