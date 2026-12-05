"""Differential test: compare oehrpy's OPT validator with what EHRBase accepts.

For every OPT in the corpus (see ``corpus.py``) and every synthetic
conformance case (see ``synthetic.py``) this:

1. validates it with :class:`oehrpy.validation.opt.OPTValidator`; any
   error-severity issue counts as "oehrpy rejects";
2. uploads it to EHRBase (``POST /definition/template/adl1.4``); a 2xx answer
   counts as "EHRBase accepts";
3. deletes it again through EHRBase's admin API, so every case starts clean.

Each case ends up as one of:

- ``agree_accept`` / ``agree_reject``: both say the same
- ``false_positive``: oehrpy reports an error, EHRBase accepts the template
- ``false_negative``: oehrpy passes it, EHRBase rejects it
- ``inconclusive``: EHRBase answered 409 because a template with that ID was
  already stored (for example one it accepted without a template_id, which
  can't be deleted again). Run against a fresh stack to avoid these.

Run it against a throwaway EHRBase stack (the admin API must be on, as in
``docker-compose.yml``)::

    docker compose -p oehrpy-differential up -d --wait postgres ehrbase
    python -m tests.differential.run
    docker compose -p oehrpy-differential down -v

The report is written to ``.cache/opt-differential/report.{json,md}``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx

import oehrpy
from oehrpy.validation.opt import OPTValidator

from .corpus import REPO_ROOT, fetch_corpus, load_manifest
from .synthetic import build_cases

OUT_DIR = REPO_ROOT / ".cache" / "opt-differential"
Outcome = Literal[
    "agree_accept", "agree_reject", "false_positive", "false_negative", "inconclusive"
]
OUTCOMES: tuple[Outcome, ...] = (
    "agree_accept",
    "agree_reject",
    "false_positive",
    "false_negative",
    "inconclusive",
)

_TEMPLATE_ID = re.compile(r"<template_id>\s*<value>([^<]*)</value>")


@dataclass
class CaseResult:
    """oehrpy's and EHRBase's verdict on one OPT."""

    name: str
    source: Literal["corpus", "synthetic"]
    outcome: Outcome
    oehrpy_errors: list[str]
    ehrbase_status: int
    ehrbase_message: str
    expected: str | None = None  # conformance-schedule expectation, synthetic cases only
    oehrpy_error_messages: list[str] = field(default_factory=list)


def make_validator(xsd: bool) -> tuple[OPTValidator, str]:
    """An OPTValidator with the XSD check on or off, and a label for the report.

    Works with oehrpy versions that predate the XSD check.
    """
    try:
        validator = OPTValidator(check_xsd=xsd)  # type: ignore[call-arg]
    except TypeError:
        return OPTValidator(), "not in this oehrpy version"
    if not xsd:
        return validator, "off"
    from oehrpy.validation.opt.xsd_check import lxml_available

    return validator, "on" if lxml_available() else "off (lxml not installed)"


def classify(oehrpy_rejects: bool, ehrbase_accepts: bool) -> Outcome:
    """Compare the two verdicts."""
    if oehrpy_rejects:
        return "false_positive" if ehrbase_accepts else "agree_reject"
    return "agree_accept" if ehrbase_accepts else "false_negative"


def template_id_of(content: bytes) -> str | None:
    """The template_id of an OPT, read with a regex so broken XML still works."""
    match = _TEMPLATE_ID.search(content.decode("utf-8", errors="replace"))
    return match.group(1).strip() if match and match.group(1).strip() else None


def _short(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


class EHRBase:
    """The few raw EHRBase calls the differential run needs."""

    def __init__(self, url: str, user: str, password: str, admin_user: str, admin_password: str):
        self.http = httpx.Client(base_url=url.rstrip("/"), auth=(user, password), timeout=120)
        self.admin_auth = (admin_user, admin_password)

    def version(self) -> str:
        response = self.http.get("/rest/status", headers={"Accept": "application/json"})
        response.raise_for_status()
        data = response.json()
        return str(data.get("ehrbase_version") or data.get("version") or data)

    def upload(self, content: bytes) -> tuple[int, str]:
        response = self.http.post(
            "/rest/openehr/v1/definition/template/adl1.4",
            content=content,
            headers={"Content-Type": "application/xml", "Accept": "*/*"},
        )
        if response.status_code == 406:
            # A content-negotiation failure says nothing about the template.
            raise RuntimeError(f"EHRBase refused the Accept header: {_short(response.text)}")
        return response.status_code, _short(response.text)

    def delete(self, template_id: str) -> int:
        quoted = urllib.parse.quote(template_id, safe="")
        response = self.http.delete(f"/rest/admin/template/{quoted}", auth=self.admin_auth)
        return response.status_code

    def close(self) -> None:
        self.http.close()


def run_case(
    ehrbase: EHRBase,
    validator: OPTValidator,
    name: str,
    source: Literal["corpus", "synthetic"],
    content: bytes,
    expected: str | None = None,
) -> CaseResult:
    """Validate, upload and clean up one OPT."""
    if content.strip():
        result = validator.validate_string(content.decode("utf-8-sig", errors="replace"))
        errors = [i for i in result.issues if i.severity == "error"]
    else:  # the validator has nothing to parse; EHRBase must reject it
        errors = []

    template_id = template_id_of(content)
    if template_id:
        ehrbase.delete(template_id)  # leftovers from an earlier, interrupted run
    status, message = ehrbase.upload(content)
    accepted = 200 <= status < 300
    if accepted and template_id:
        deleted = ehrbase.delete(template_id)
        if deleted not in (200, 204):
            print(f"  warning: could not delete {template_id!r} (HTTP {deleted})", file=sys.stderr)

    # An empty file can't be validated, but oehrpy treats it as invalid XML.
    oehrpy_rejects = bool(errors) or not content.strip()
    outcome: Outcome = "inconclusive" if status == 409 else classify(oehrpy_rejects, accepted)
    return CaseResult(
        name=name,
        source=source,
        outcome=outcome,
        oehrpy_errors=sorted({i.code for i in errors})
        or (["XML_INVALID"] if not content.strip() else []),
        oehrpy_error_messages=[_short(i.message, 200) for i in errors[:5]],
        ehrbase_status=status,
        ehrbase_message="" if accepted else message,
        expected=expected,
    )


def render_markdown(meta: dict[str, object], results: list[CaseResult]) -> str:
    """A human-readable report: summary table, then every disagreement."""
    counts = Counter(r.outcome for r in results)
    lines = [
        "# OPT validator vs EHRBase: differential report",
        "",
        f"- Date: {meta['date']}",
        f"- oehrpy: {meta['oehrpy_version']} (XSD check: {meta['xsd_check']})",
        f"- EHRBase: {meta['ehrbase_version']}",
        f"- Corpus: {meta['corpus']}",
        f"- Cases: {len(results)}",
        "",
        "| Outcome | Count |",
        "|---|---|",
    ]
    for outcome in OUTCOMES:
        lines.append(f"| {outcome} | {counts.get(outcome, 0)} |")

    synthetic = [r for r in results if r.source == "synthetic"]
    if synthetic:
        lines += ["", "## Conformance-schedule cases", ""]
        lines += ["| Case | Expected | EHRBase | oehrpy errors |", "|---|---|---|---|"]
        for r in synthetic:
            verdict = "accept" if 200 <= r.ehrbase_status < 300 else f"reject ({r.ehrbase_status})"
            lines.append(
                f"| {r.name} | {r.expected} | {verdict} | {', '.join(r.oehrpy_errors) or '-'} |"
            )

    for outcome, title in (
        ("false_positive", "False positives: oehrpy errors, EHRBase accepts"),
        ("false_negative", "False negatives: oehrpy passes, EHRBase rejects"),
        ("inconclusive", "Inconclusive: template ID already stored on the server"),
    ):
        cases = [r for r in results if r.outcome == outcome]
        lines += ["", f"## {title} ({len(cases)})", ""]
        if not cases:
            lines.append("None.")
        for r in cases:
            lines.append(f"### `{r.name}` ({r.source})")
            lines.append("")
            if r.oehrpy_errors:
                lines.append(f"- oehrpy: {', '.join(r.oehrpy_errors)}")
                lines += [f"  - {m}" for m in r.oehrpy_error_messages]
            lines.append(f"- EHRBase: HTTP {r.ehrbase_status} {r.ehrbase_message}".rstrip())
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare oehrpy's OPT validator with EHRBase.")
    parser.add_argument(
        "--ehrbase-url", default=os.getenv("EHRBASE_URL", "http://localhost:8080/ehrbase")
    )
    parser.add_argument("--user", default=os.getenv("EHRBASE_USER", "ehrbase-user"))
    parser.add_argument("--password", default=os.getenv("EHRBASE_PASSWORD", "SuperSecretPassword"))
    parser.add_argument("--admin-user", default=os.getenv("EHRBASE_ADMIN_USER", "ehrbase-admin"))
    parser.add_argument(
        "--admin-password", default=os.getenv("EHRBASE_ADMIN_PASSWORD", "EvenMoreSecretPassword")
    )
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="report directory")
    parser.add_argument("--no-corpus", action="store_true", help="synthetic cases only")
    parser.add_argument("--no-xsd", action="store_true", help="validate without the XSD check")
    args = parser.parse_args(argv)

    validator, xsd_label = make_validator(not args.no_xsd)
    ehrbase = EHRBase(
        args.ehrbase_url, args.user, args.password, args.admin_user, args.admin_password
    )
    results: list[CaseResult] = []
    try:
        ehrbase_version = ehrbase.version()
        commit, _ = load_manifest()
        if not args.no_corpus:
            for path in fetch_corpus():
                print(f"corpus    {path.name}", file=sys.stderr)
                results.append(run_case(ehrbase, validator, path.name, "corpus", path.read_bytes()))
        for case in build_cases():
            print(f"synthetic {case.name}", file=sys.stderr)
            results.append(
                run_case(
                    ehrbase,
                    validator,
                    case.name,
                    "synthetic",
                    case.content.encode("utf-8"),
                    case.expected,
                )
            )
    finally:
        ehrbase.close()

    meta: dict[str, object] = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "oehrpy_version": getattr(oehrpy, "__version__", "unknown"),
        "xsd_check": xsd_label,
        "ehrbase_version": ehrbase_version,
        "corpus": "skipped" if args.no_corpus else f"ehrbase/openEHR_SDK test-data @ {commit[:12]}",
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(
        json.dumps({"meta": meta, "results": [asdict(r) for r in results]}, indent=2) + "\n",
        encoding="utf-8",
    )
    (args.out / "report.md").write_text(render_markdown(meta, results), encoding="utf-8")

    counts = Counter(r.outcome for r in results)
    print(
        f"{len(results)} cases: "
        + ", ".join(f"{k} {counts.get(k, 0)}" for k in OUTCOMES)
        + f"\nReport: {args.out / 'report.md'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
