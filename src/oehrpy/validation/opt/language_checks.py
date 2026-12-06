"""Checks on translations in a template's ontology.

The other term checks read the template's primary language only. When the
ontology also carries other languages, each of them should define the same
at-codes as the primary language; a code with no translation shows up as an
empty or fallback label for users of that language.

Two serialisations carry languages (see ``term_definitions``):

* standard form: ``<term_definitions code="at0001" language="de">`` inside each
  archetype root; a term without a ``language`` attribute is in the primary
  language. EHRBase itself keeps a single language per template.
* nested form: ``<term_definitions language="de"><items code="at0001">`` for the
  whole template.
"""

from __future__ import annotations

from xml.etree.ElementTree import Element

from .issue_codes import MISSING_TRANSLATION
from .term_definitions import _local

IssueData = dict[str, str | None]

MAX_CODES_LISTED = 8


def _archetype_id(el: Element) -> str | None:
    for child in el:
        if _local(child.tag) == "archetype_id":
            for val in child:
                if _local(val.tag) == "value" and val.text and val.text.strip():
                    return val.text.strip()
    return None


def _issue(language: str, primary: str, missing: set[str], where: str) -> IssueData:
    codes = sorted(missing)
    listed = ", ".join(codes[:MAX_CODES_LISTED])
    more = f" and {len(codes) - MAX_CODES_LISTED} more" if len(codes) > MAX_CODES_LISTED else ""
    return {
        "severity": "warning",
        "category": "semantic",
        "code": MISSING_TRANSLATION,
        "message": f"Language '{language}' has no term definition for {len(codes)} code(s) "
        f"defined in '{primary}'{where}: {listed}{more}.",
        "xpath": None,
        "node_id": codes[0],
        "archetype_id": where.removeprefix(" in ") or None,
        "suggestion": f"Translate the missing terms into '{language}', or remove the "
        f"'{language}' terms.",
    }


def check_translations(root: Element, language: str = "en") -> list[IssueData]:
    """Report codes defined in the primary language but missing in another one."""
    issues: list[IssueData] = []

    # Standard form: per archetype root
    for el in root.iter():
        arch_id = _archetype_id(el)
        if arch_id is None:
            continue
        by_language: dict[str, set[str]] = {}
        for child in el:
            code = child.get("code")
            if _local(child.tag) == "term_definitions" and code:
                by_language.setdefault(child.get("language") or language, set()).add(code)
        primary_codes = by_language.get(language, set())
        for other, codes in sorted(by_language.items()):
            missing = primary_codes - codes
            if other != language and missing:
                issues.append(_issue(other, language, missing, f" in {arch_id}"))

    # Nested form: one group per language for the whole template
    nested: dict[str, set[str]] = {}
    for el in root.iter():
        if _local(el.tag) == "term_definitions" and not el.get("code") and el.get("language"):
            codes = nested.setdefault(el.get("language", ""), set())
            codes.update(
                i.get("code", "") for i in el if _local(i.tag) == "items" and i.get("code")
            )
    primary_nested = nested.get(language)
    if primary_nested:
        for other, codes in sorted(nested.items()):
            missing = primary_nested - codes
            if other != language and missing:
                issues.append(_issue(other, language, missing, ""))

    return issues
