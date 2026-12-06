"""Category A (schema): validate an OPT against the official OPT 1.4 XSD.

The schemas in ``xsd/`` are the openEHR ITS-XML schemas
(``openEHR/specifications-ITS-XML``, ``components/AM/Release-1.4/Template.xsd``
and the RM 1.1.0 / BASE 1.2.0 schemas it includes), vendored unmodified.

**Namespace.** Since 2019 those schemas declare the target namespace
``http://schemas.openehr.org/v2``, while OPT 1.4 files written by Archetype
Designer, Ocean Template Designer and EHRBase use ``http://schemas.openehr.org/v1``.
The schemas are otherwise the same, so the namespace is swapped from ``v2`` to
``v1`` in memory when they are loaded. The files on disk stay byte-identical to
upstream.

**Which XSD.** This is the openEHR schema, not CaboLabs' ``openEHR-OPT`` XSD or
Ocean's. They differ in a few places (``default_values``, ``is_controlled``,
``annotation``, ``view``), so a file can pass one and fail another.

Schema validation needs ``lxml`` (``pip install oehrpy[xsd]``). Without it the
check is skipped and a single info issue says so.
"""

from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from .issue_codes import XSD_CHECK_UNAVAILABLE, XSD_VIOLATION

IssueData = dict[str, str | None]

XSD_DIR = Path(__file__).parent / "xsd"
TEMPLATE_XSD = XSD_DIR / "AM" / "Release-1.4" / "Template.xsd"

_UPSTREAM_NS = b"http://schemas.openehr.org/v2"
_OPT_NS = b"http://schemas.openehr.org/v1"

# Stop after this many schema errors; one broken subtree can cascade.
MAX_XSD_ISSUES = 50


def _make_issue(
    code: str,
    message: str,
    severity: Literal["error", "warning", "info"] = "warning",
    xpath: str | None = None,
    suggestion: str | None = None,
) -> IssueData:
    return {
        "severity": severity,
        "category": "wellformedness",
        "code": code,
        "message": message,
        "xpath": xpath,
        "node_id": None,
        "archetype_id": None,
        "suggestion": suggestion,
    }


def lxml_available() -> bool:
    """True when ``lxml`` is installed, so the schema check can run."""
    return importlib.util.find_spec("lxml") is not None


def _safe_parser(etree: Any) -> Any:
    """An lxml parser that never fetches entities, DTDs or anything over the network."""
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        huge_tree=False,
    )


@lru_cache(maxsize=1)
def load_schema() -> Any:
    """Load the vendored OPT 1.4 schema with its namespace swapped to ``v1``."""
    from lxml import etree

    class _VendoredResolver(etree.Resolver):  # type: ignore[misc]
        """Serve ``xs:include`` targets from ``xsd/`` with the namespace swapped."""

        def resolve(self, url: str, pubid: str | None, context: Any) -> Any:
            path = Path(url.removeprefix("file://")).resolve()
            if XSD_DIR.resolve() not in path.parents:
                return None  # only ever load the vendored files
            data = path.read_bytes().replace(_UPSTREAM_NS, _OPT_NS)
            return self.resolve_string(data, context, base_url=str(path))

    parser = _safe_parser(etree)
    parser.resolvers.add(_VendoredResolver())
    data = TEMPLATE_XSD.read_bytes().replace(_UPSTREAM_NS, _OPT_NS)
    schema_doc = etree.fromstring(data, parser, base_url=str(TEMPLATE_XSD))
    return etree.XMLSchema(schema_doc)


def _clean_message(message: str) -> str:
    """Drop the ``{http://schemas.openehr.org/v1}`` prefixes lxml adds to element names."""
    return message.replace("{" + _OPT_NS.decode() + "}", "")


def _named_path(doc: Any, lxml_path: str | None) -> str | None:
    """Turn lxml's ``/*/*[6]/*[2]`` into ``/template/definition/attributes[2]``.

    Each step is the element's local name, with a 1-based index only when it
    has same-named siblings, as the other OPT checks write their paths.
    """
    if not lxml_path:
        return None
    try:
        found = doc.getroottree().xpath(lxml_path)
    except Exception:  # noqa: BLE001 - lxml raises several XPath error types
        return lxml_path
    if not found:
        return lxml_path
    steps: list[str] = []
    node = found[0]
    while node is not None:
        local = node.tag.split("}")[-1] if isinstance(node.tag, str) else "?"
        parent = node.getparent()
        if parent is not None:
            same = [c for c in parent if c.tag == node.tag]
            if len(same) > 1:
                local = f"{local}[{same.index(node) + 1}]"
        steps.append(local)
        node = parent
    return "/" + "/".join(reversed(steps))


def check_xsd(xml_bytes: bytes) -> list[IssueData]:
    """Validate raw OPT bytes against the OPT 1.4 XSD.

    Each schema error becomes an ``XSD_VIOLATION`` warning with the line number
    in the message and lxml's element path as ``xpath``. A violation is a
    warning, not an error: CDRs such as EHRBase accept some files that fail the
    schema, so it does not by itself make a template unusable.

    Documents whose root is not in the OPT 1.4 namespace are skipped; the
    well-formedness checks already report that.
    """
    if not lxml_available():
        return [
            _make_issue(
                XSD_CHECK_UNAVAILABLE,
                "XSD schema check skipped: lxml is not installed.",
                severity="info",
                suggestion="Install it with 'pip install oehrpy[xsd]' to validate "
                "against the OPT 1.4 schema.",
            )
        ]

    from lxml import etree

    try:
        doc = etree.fromstring(xml_bytes, _safe_parser(etree))
    except etree.XMLSyntaxError:
        return []  # not well-formed; reported as XML_INVALID by the caller
    if etree.QName(doc).namespace != _OPT_NS.decode():
        return []

    schema = load_schema()
    if schema.validate(doc):
        return []

    errors = list(schema.error_log)
    issues: list[IssueData] = [
        _make_issue(
            XSD_VIOLATION,
            f"Line {error.line}: {_clean_message(error.message)}",
            xpath=_named_path(doc, error.path),
            suggestion="The template does not match the OPT 1.4 XML schema. Fix it in "
            "the template editor and re-export, or edit the element named above.",
        )
        for error in errors[:MAX_XSD_ISSUES]
    ]
    if len(errors) > MAX_XSD_ISSUES:
        issues.append(
            _make_issue(
                XSD_VIOLATION,
                f"{len(errors) - MAX_XSD_ISSUES} more schema errors not shown.",
                severity="info",
            )
        )
    return issues
