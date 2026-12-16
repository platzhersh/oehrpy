"""
FLAT -> Canonical JSON conversion.

A FLAT key only carries node names, so the RM types and ``archetype_node_id``
values of a composition have to come from somewhere else (ADR-0005: the Web
Template is the source of truth). Two strategies share one entry point,
:func:`flat_to_canonical`:

* **With a Web Template** the composition is built exactly: node RM types,
  archetype node ids and the canonical attribute layout (``content``, ``data``,
  ``events``, ``items``, ...) are derived from each node's ``aqlPath``.
* **Without one** a best-effort structure is guessed from the key names and
  the ``|attribute`` suffixes (``|magnitude`` + ``|unit`` -> ``DV_QUANTITY``).
  The result has no ``archetype_node_id`` values and is not valid for a CDR;
  it is meant for inspection.

This module is the reference implementation. The website converter
(``website/src/pages/converter.astro``) runs it in the browser through Pyodide.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

__all__ = ["FlatToCanonicalResult", "flat_to_canonical"]

_RESERVED = frozenset({"__proto__", "prototype", "constructor"})
_MULTI_ATTRS = frozenset(
    {"content", "items", "events", "activities", "rows", "links", "other_participations", "parts"}
)
_SETTING_CODES = {
    "home": "225",
    "emergency care": "227",
    "primary medical care": "228",
    "primary nursing care": "229",
    "primary allied health care": "230",
    "midwifery care": "231",
    "secondary medical care": "232",
    "secondary nursing care": "233",
    "secondary allied health care": "234",
    "complementary health care": "235",
    "dental care": "236",
    "nursing home care": "237",
    "other care": "238",
}
_STRUCTURAL_TYPES = frozenset(
    {
        "COMPOSITION",
        "SECTION",
        "OBSERVATION",
        "EVALUATION",
        "INSTRUCTION",
        "ACTION",
        "ADMIN_ENTRY",
        "GENERIC_ENTRY",
        "ACTIVITY",
        "CLUSTER",
        "POINT_EVENT",
        "INTERVAL_EVENT",
        "EVENT",
        "EVENT_CONTEXT",
        "ITEM_TREE",
        "ITEM_LIST",
        "ITEM_SINGLE",
        "ITEM_TABLE",
        "HISTORY",
        "ELEMENT",
        "ISM_TRANSITION",
        "INSTRUCTION_DETAILS",
    }
)
_EVENT_TYPES = frozenset({"POINT_EVENT", "INTERVAL_EVENT", "EVENT"})
_INDEX_RE = re.compile(r"^(.+):(\d+)$")


@dataclass
class FlatToCanonicalResult:
    """Outcome of :func:`flat_to_canonical`."""

    composition: dict[str, Any]
    warnings: list[str] = field(default_factory=list)
    exact: bool = False
    """True when a Web Template was used (False for the best-effort guess)."""


# ── Small constructors ──────────────────────────────────────────────


def _dv_text(value: Any) -> dict[str, Any]:
    return {"_type": "DV_TEXT", "value": value}


def _code_phrase(terminology: str, code: Any) -> dict[str, Any]:
    return {
        "_type": "CODE_PHRASE",
        "terminology_id": {"_type": "TERMINOLOGY_ID", "value": terminology},
        "code_string": code,
    }


def _dv_coded(value: Any, terminology: str, code: Any) -> dict[str, Any]:
    return {
        "_type": "DV_CODED_TEXT",
        "value": value,
        "defining_code": _code_phrase(terminology, code),
    }


def _humanize(node_id: str) -> str:
    s = node_id.replace("_", " ")
    return s[:1].upper() + s[1:]


def _num(v: Any) -> Any:
    """Coerce numeric strings to numbers; leave everything else alone.

    Integer-form strings go through ``int`` directly so large values keep their precision.
    """
    if not isinstance(v, str) or v.strip() == "":
        return v
    text = v.strip()
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    try:
        return float(text)
    except ValueError:
        return v


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    return isinstance(v, int) or (isinstance(v, float) and v.is_integer())


# ── FLAT parsing ────────────────────────────────────────────────────


@dataclass
class _Entry:
    key: str
    segs: list[tuple[str, int | None]]
    attr: str
    value: Any
    used: bool = False


@dataclass
class _Parsed:
    entries: list[_Entry]
    ctx: dict[str, Any]
    skipped: int


def _parse_entries(flat: dict[str, Any]) -> _Parsed:
    entries: list[_Entry] = []
    ctx: dict[str, Any] = {}
    skipped = 0
    for key, value in flat.items():
        if isinstance(value, (dict, list)):
            skipped += 1
            continue
        if key.startswith("ctx/"):
            ctx[key[4:]] = value
            continue
        path, sep, attr = key.partition("|")
        segs: list[tuple[str, int | None]] = []
        for part in path.split("/"):
            m = _INDEX_RE.match(part)
            segs.append((m.group(1), int(m.group(2))) if m else (part, None))
        if any(s[0] in _RESERVED for s in segs) or attr in _RESERVED:
            continue
        entries.append(_Entry(key, segs, attr if sep else "", value))
    return _Parsed(entries, ctx, skipped)


def _fold_composer_meta(entries: list[_Entry], root_id: str) -> list[_Entry]:
    """Treat ``<root>/id_scheme`` and ``<root>/id_namespace`` as ``composer|id_*``.

    ``FlatContext`` writes the composer reference metadata at the composition
    root, next to ``<root>/composer|id``. Fold it into the composer's own
    attributes so it is neither dropped nor reported as an unmatched path.
    """
    has_composer_id = any(
        e.attr == "id"
        and len(e.segs) == 2
        and e.segs[0][0] == root_id
        and e.segs[1] == ("composer", e.segs[1][1])
        and e.segs[1][1] in (None, 0)
        for e in entries
    )
    if not has_composer_id:
        return entries
    folded: list[_Entry] = []
    for e in entries:
        if (
            len(e.segs) == 2
            and e.segs[0][0] == root_id
            and e.segs[1][0] in ("id_scheme", "id_namespace")
            and e.attr == ""
        ):
            folded.append(_Entry(e.key, [e.segs[0], ("composer", None)], e.segs[1][0], e.value))
        else:
            folded.append(e)
    return folded


_Groups = dict[str, dict[int, list[_Entry]]]


def _child_groups(entries: list[_Entry], level: int) -> _Groups:
    """Group entries by the segment at ``level``: id -> index -> entries (insertion ordered)."""
    groups: _Groups = {}
    for e in entries:
        if len(e.segs) <= level:
            continue
        node_id, idx = e.segs[level]
        groups.setdefault(node_id, {}).setdefault(0 if idx is None else idx, []).append(e)
    # Occurrence order must not depend on the order of the JSON keys.
    return {node_id: dict(sorted(by_idx.items())) for node_id, by_idx in groups.items()}


def _attrs_of(entries: list[_Entry], level: int, mark_used: bool = False) -> dict[str, Any]:
    """The |attribute -> value map of entries ending exactly at ``level`` segments."""
    attrs: dict[str, Any] = {}
    for e in entries:
        if len(e.segs) == level:
            attrs[e.attr] = e.value
            if mark_used:
                e.used = True
    return attrs


def _first(by_idx: dict[int, list[_Entry]]) -> list[_Entry]:
    return next(iter(by_idx.values()))


def _party_from_attrs(a: dict[str, Any]) -> dict[str, Any] | None:
    if "name" not in a and "id" not in a:
        return None
    party: dict[str, Any] = {"_type": "PARTY_IDENTIFIED"}
    if "name" in a:
        party["name"] = a["name"]
    if "id" in a:
        if "id_scheme" in a or "id_namespace" in a:
            party["external_ref"] = {
                "_type": "PARTY_REF",
                "namespace": a.get("id_namespace") or "default",
                "type": "PERSON",
                "id": {
                    "_type": "GENERIC_ID",
                    "value": a["id"],
                    "scheme": a.get("id_scheme") or "default",
                },
            }
        else:
            ident: dict[str, Any] = {"_type": "DV_IDENTIFIER", "id": a["id"]}
            for k in ("type", "issuer", "assigner"):
                if k in a:
                    ident[k] = a[k]
            party["identifiers"] = [ident]
    return party


def _merge_party(into: dict[str, Any], other: dict[str, Any]) -> None:
    """Fold a further party instance (e.g. ``composer:1|id``) into the first one."""
    if "name" not in into and "name" in other:
        into["name"] = other["name"]
    if "external_ref" not in into and "external_ref" in other:
        into["external_ref"] = other["external_ref"]
    if other.get("identifiers"):
        into.setdefault("identifiers", []).extend(other["identifiers"])


# ── Best-effort (no Web Template) ───────────────────────────────────


def _guess_value(a: dict[str, Any]) -> dict[str, Any] | None:
    """Pick the RM data type from the |attributes present."""
    if "magnitude" in a and "unit" in a:
        q: dict[str, Any] = {
            "_type": "DV_QUANTITY",
            "magnitude": _num(a["magnitude"]),
            "units": a["unit"],
        }
        if "precision" in a:
            q["precision"] = _num(a["precision"])
        return q
    if "numerator" in a or "denominator" in a:
        p: dict[str, Any] = {
            "_type": "DV_PROPORTION",
            "numerator": _num(a.get("numerator")),
            "denominator": _num(a.get("denominator")),
        }
        if "type" in a:
            p["type"] = _num(a["type"])
        return p
    if "ordinal" in a:
        return {
            "_type": "DV_ORDINAL",
            "value": _num(a["ordinal"]),
            "symbol": _dv_coded(
                a["value"] if "value" in a else a.get("code"),
                a.get("terminology") or "local",
                a.get("code"),
            ),
        }
    if "code" in a:
        return _dv_coded(
            a["value"] if "value" in a else a["code"],
            a.get("terminology") or "local",
            a["code"],
        )
    if "id" in a:
        d: dict[str, Any] = {"_type": "DV_IDENTIFIER", "id": a["id"]}
        for k in ("type", "issuer", "assigner"):
            if k in a:
                d[k] = a[k]
        return d
    if "formalism" in a:
        return {"_type": "DV_PARSABLE", "value": a.get("value"), "formalism": a["formalism"]}
    if "magnitude" in a:
        m = _num(a["magnitude"])
        if _is_int(m):
            return {"_type": "DV_COUNT", "magnitude": m}
        return {"_type": "DV_QUANTITY", "magnitude": m}
    if "value" in a:
        return _dv_text(a["value"])
    if "" in a:
        v = a[""]
        if isinstance(v, bool):
            return {"_type": "DV_BOOLEAN", "value": v}
        if isinstance(v, (int, float)):
            if _is_int(v):
                return {"_type": "DV_COUNT", "magnitude": v}
            return {"_type": "DV_QUANTITY", "magnitude": v}
        if isinstance(v, str):
            if re.match(r"^\d{4}-\d{2}-\d{2}T", v):
                return {"_type": "DV_DATE_TIME", "value": v}
            if re.match(r"^\d{4}(-\d{2}(-\d{2})?)?$", v):
                return {"_type": "DV_DATE", "value": v}
            if re.match(r"^\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$", v):
                return {"_type": "DV_TIME", "value": v}
            if re.match(r"^P(?=\d|T\d)", v):
                return {"_type": "DV_DURATION", "value": v}
            if re.match(r"^https?://", v):
                return {"_type": "DV_URI", "value": v}
            return _dv_text(v)
    return None


def _guess_items(groups: _Groups, level: int) -> list[dict[str, Any]]:
    return [
        _guess_item(node_id, es, level)
        for node_id, by_idx in groups.items()
        for es in by_idx.values()
    ]


def _guess_item(node_id: str, es: list[_Entry], level: int) -> dict[str, Any]:
    a = _attrs_of(es, level, True)
    sub = _child_groups(es, level)
    name = _dv_text(_humanize(node_id))
    if not sub:
        el: dict[str, Any] = {"_type": "ELEMENT", "name": name}
        v = _guess_value(a)
        if v:
            el["value"] = v
        return el
    return {"_type": "CLUSTER", "name": name, "items": _guess_items(sub, level + 1)}


def _tree(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"_type": "ITEM_TREE", "name": _dv_text("Tree"), "items": items}


def _guess_entry(node_id: str, es: list[_Entry], level: int) -> dict[str, Any]:
    for e in es:
        if len(e.segs) == level:
            e.used = True
    sub = _child_groups(es, level)
    name = _dv_text(_humanize(node_id))
    event_ids = [cid for cid in sub if "event" in cid]

    if not event_ids:
        return {"_type": "EVALUATION", "name": name, "data": _tree(_guess_items(sub, level + 1))}

    entry: dict[str, Any] = {"_type": "OBSERVATION", "name": name}
    events: list[dict[str, Any]] = []
    history: dict[str, Any] = {"_type": "HISTORY", "name": _dv_text("history"), "events": events}
    protocol: _Groups = {}
    for cid, by_idx in sub.items():
        if cid in event_ids:
            for ees in by_idx.values():
                for e in ees:
                    if len(e.segs) == level + 1:
                        e.used = True
                esub = _child_groups(ees, level + 1)
                ev: dict[str, Any] = {
                    "_type": "INTERVAL_EVENT" if "interval" in cid else "POINT_EVENT",
                    "name": _dv_text(_humanize(cid)),
                }
                if "time" in esub:
                    t = _attrs_of(_first(esub.pop("time")), level + 2, True)
                    if "" in t:
                        ev["time"] = {"_type": "DV_DATE_TIME", "value": t[""]}
                ev["data"] = _tree(_guess_items(esub, level + 2))
                events.append(ev)
        elif cid == "origin":
            o = _attrs_of(_first(by_idx), level + 1, True)
            if "" in o:
                history["origin"] = {"_type": "DV_DATE_TIME", "value": o[""]}
        elif cid in ("language", "encoding"):
            lang = _attrs_of(_first(by_idx), level + 1, True)
            if "code" in lang:
                default = "ISO_639-1" if cid == "language" else "IANA_character-sets"
                entry[cid] = _code_phrase(lang.get("terminology") or default, lang["code"])
        else:
            protocol[cid] = by_idx
    entry["data"] = history
    if protocol:
        entry["protocol"] = _tree(_guess_items(protocol, level + 1))
    return entry


def _guess_context(es: list[_Entry]) -> dict[str, Any]:
    for e in es:
        if len(e.segs) == 2:
            e.used = True
    ctx_obj: dict[str, Any] = {"_type": "EVENT_CONTEXT"}
    rest: _Groups = {}
    for cid, by_idx in _child_groups(es, 2).items():
        a = _attrs_of(_first(by_idx), 3, True)
        if cid in ("start_time", "end_time") and "" in a:
            ctx_obj[cid] = {"_type": "DV_DATE_TIME", "value": a[""]}
        elif cid == "setting" and "code" in a:
            ctx_obj["setting"] = _dv_coded(
                a["value"] if "value" in a else a["code"],
                a.get("terminology") or "openehr",
                a["code"],
            )
        else:
            rest[cid] = by_idx
    if rest:
        ctx_obj["other_context"] = _tree(_guess_items(rest, 3))
    return ctx_obj


def _build_guess(parsed: _Parsed) -> FlatToCanonicalResult:
    entries = parsed.entries
    if not entries:
        return FlatToCanonicalResult({}, ["No FLAT paths found"])

    root_id = entries[0].segs[0][0]
    entries = _fold_composer_meta(entries, root_id)
    root_entries = [e for e in entries if e.segs[0][0] == root_id]
    comp: dict[str, Any] = {
        "_type": "COMPOSITION",
        "name": _dv_text(_humanize(root_id)),
        "category": _dv_coded("event", "openehr", "433"),
    }
    content: list[dict[str, Any]] = []
    for node_id, by_idx in _child_groups(root_entries, 1).items():
        first = _first(by_idx)
        if node_id in ("language", "territory"):
            a = _attrs_of(first, 2, True)
            if "code" in a:
                default = "ISO_639-1" if node_id == "language" else "ISO_3166-1"
                comp[node_id] = _code_phrase(a.get("terminology") or default, a["code"])
        elif node_id == "composer":
            for es in by_idx.values():
                party = _party_from_attrs(_attrs_of(es, 2, True))
                if party and "composer" in comp:
                    _merge_party(comp["composer"], party)
                elif party:
                    comp["composer"] = party
        elif node_id == "category":
            a = _attrs_of(first, 2, True)
            if "code" in a:
                comp["category"] = _dv_coded(
                    a["value"] if "value" in a else a["code"],
                    a.get("terminology") or "openehr",
                    a["code"],
                )
        elif node_id == "context":
            comp["context"] = _guess_context(first)
        else:
            content.extend(_guess_entry(node_id, es, 2) for es in by_idx.values())
    if content:
        comp["content"] = content
    warnings: list[str] = []
    _apply_ctx(comp, parsed.ctx, warnings)
    warnings.append(
        "Best-effort: RM types are guessed from key names and |suffixes and "
        "archetype_node_ids are missing. Add a Web Template for an exact result."
    )
    return FlatToCanonicalResult(comp, warnings, exact=False)


# ── Web Template driven ─────────────────────────────────────────────

_STEP_RE = re.compile(r"/([A-Za-z_]+)(?:\[((?:'[^']*'|[^\]'])*)\])?")
_NODE_ID_RE = re.compile(r"^(at\d|id\d|openEHR-)")


def _parse_aql_steps(path: str | None) -> list[tuple[str, str | None]]:
    steps: list[tuple[str, str | None]] = []
    for m in _STEP_RE.finditer(path or ""):
        node_id: str | None = None
        if m.group(2):
            first = m.group(2).split(",")[0].strip()
            if _NODE_ID_RE.match(first):
                node_id = first
        steps.append((m.group(1), node_id))
    return steps


def _rel_steps(parent_path: str | None, child_path: str | None) -> list[tuple[str, str | None]]:
    pp = parent_path or ""
    cp = child_path or ""
    if pp and cp.startswith(pp):
        return _parse_aql_steps(cp[len(pp) :])
    if not pp:
        return _parse_aql_steps(cp)
    allsteps = _parse_aql_steps(cp)
    return allsteps[-1:]


def _intermediate_type(parent_type: str | None, attr: str) -> str:
    if attr == "data":
        return "HISTORY" if parent_type == "OBSERVATION" else "ITEM_TREE"
    return {
        "activities": "ACTIVITY",
        "ism_transition": "ISM_TRANSITION",
        "instruction_details": "INSTRUCTION_DETAILS",
    }.get(attr, "ITEM_TREE")


def _input(node: dict[str, Any], suffix: str) -> dict[str, Any] | None:
    for i in node.get("inputs") or []:
        if i.get("suffix") == suffix:
            return i  # type: ignore[no-any-return]
    return None


def _value_from_template(
    node: dict[str, Any], a: dict[str, Any], warnings: list[str]
) -> dict[str, Any] | None:
    t = node.get("rmType")
    scalar = a[""] if "" in a else a.get("value")
    if t == "DV_QUANTITY":
        q: dict[str, Any] = {"_type": t, "magnitude": _num(a.get("magnitude"))}
        unit = a.get("unit")
        ui = _input(node, "unit")
        if unit is None and ui and len(ui.get("list") or []) == 1:
            unit = ui["list"][0]["value"]
        if unit is not None:
            q["units"] = unit
        if "precision" in a:
            q["precision"] = _num(a["precision"])
        return q
    if t == "DV_COUNT":
        return {"_type": t, "magnitude": _num(a.get("magnitude", scalar))}
    if t == "DV_TEXT":
        return _dv_text(scalar)
    if t == "DV_CODED_TEXT":
        ci = _input(node, "code")
        term = a.get("terminology") or (ci or {}).get("terminology") or "local"
        label = a.get("value")
        if label is None and ci:
            for item in ci.get("list") or []:
                if item.get("value") == a.get("code"):
                    label = item.get("label")
                    break
        return _dv_coded(label if label is not None else a.get("code"), term, a.get("code"))
    if t == "DV_ORDINAL":
        ci = _input(node, "code")
        items = (ci or {}).get("list") or []
        hit = next((i for i in items if i.get("value") == a.get("code")), None)
        if hit is None and "ordinal" in a:
            hit = next((i for i in items if str(i.get("ordinal")) == str(a["ordinal"])), None)
        code = a["code"] if "code" in a else (hit or {}).get("value")
        ordinal = _num(a["ordinal"]) if "ordinal" in a else (hit or {}).get("ordinal")
        label = a["value"] if "value" in a else ((hit or {}).get("label") or code)
        term = a.get("terminology") or (ci or {}).get("terminology") or "local"
        return {"_type": t, "value": ordinal, "symbol": _dv_coded(label, term, code)}
    if t == "DV_BOOLEAN":
        return {"_type": t, "value": scalar == "true" if isinstance(scalar, str) else scalar}
    if t in ("DV_DATE_TIME", "DV_DATE", "DV_TIME", "DV_DURATION", "DV_URI", "DV_EHR_URI"):
        return {"_type": t, "value": scalar}
    if t == "DV_PROPORTION":
        p: dict[str, Any] = {
            "_type": t,
            "numerator": _num(a.get("numerator")),
            "denominator": _num(a.get("denominator")),
        }
        if "type" in a:
            p["type"] = _num(a["type"])
        return p
    if t == "DV_IDENTIFIER":
        d: dict[str, Any] = {"_type": t, "id": a.get("id")}
        for k in ("type", "issuer", "assigner"):
            if k in a:
                d[k] = a[k]
        return d
    if t == "DV_PARSABLE":
        return {"_type": t, "value": a.get("value"), "formalism": a.get("formalism")}
    if t == "CODE_PHRASE":
        defaults = {"language": "ISO_639-1", "territory": "ISO_3166-1"}
        default = defaults.get(node.get("id", ""), "local")
        return _code_phrase(a.get("terminology") or default, a.get("code", scalar))
    if t in ("PARTY_PROXY", "PARTY_IDENTIFIED"):
        return _party_from_attrs(a)
    warnings.append(f"Unsupported RM type '{t}' at '{node.get('id')}' was skipped")
    return None


def _build_from_template(wt: dict[str, Any], parsed: _Parsed) -> FlatToCanonicalResult:
    warnings: list[str] = []
    tree = wt["tree"]
    intermediates: dict[int, dict[str, dict[str, Any]]] = {}

    def put(container: dict[str, Any], attr: str, obj: dict[str, Any]) -> None:
        existing = container.get(attr)
        if (
            attr not in _MULTI_ATTRS
            and isinstance(existing, dict)
            and existing.get("_type") == obj.get("_type") == "PARTY_IDENTIFIED"
        ):
            _merge_party(existing, obj)
        elif attr in _MULTI_ATTRS:
            container.setdefault(attr, []).append(obj)
        else:
            container[attr] = obj

    def ensure_intermediate(
        container: dict[str, Any], step: tuple[str, str | None]
    ) -> dict[str, Any]:
        attr, node_id = step
        known = intermediates.setdefault(id(container), {})
        key = f"{attr}[{node_id or ''}]"
        if key in known:
            return known[key]
        rm_type = _intermediate_type(container.get("_type"), attr)
        obj: dict[str, Any] = {
            "_type": rm_type,
            "name": _dv_text("history" if rm_type == "HISTORY" else "Tree"),
        }
        if node_id:
            obj["archetype_node_id"] = node_id
        put(container, attr, obj)
        known[key] = obj
        return obj

    def attach(
        parent: dict[str, Any],
        parent_obj: dict[str, Any],
        child: dict[str, Any],
        es: list[_Entry],
        level: int,
    ) -> None:
        steps = _rel_steps(parent.get("aqlPath"), child.get("aqlPath"))
        if not steps:
            steps = [(child["id"], None)]
        last = steps[-1]
        obj: dict[str, Any]
        if child.get("rmType") in _STRUCTURAL_TYPES:
            obj = {"_type": child["rmType"]}
            if child["rmType"] != "EVENT_CONTEXT":
                obj["name"] = _dv_text(
                    child.get("localizedName") or child.get("name") or _humanize(child["id"])
                )
            if child.get("nodeId"):
                obj["archetype_node_id"] = child["nodeId"]
            for e in es:
                if len(e.segs) == level:
                    e.used = True
            place_children(child, obj, es, level)
        else:
            value = _value_from_template(child, _attrs_of(es, level), warnings)
            if value is None:
                return
            for e in es:
                if len(e.segs) == level:
                    e.used = True
            obj = value
            # ELEMENT wrapper: .../items[at0004]/value
            if last[0] == "value" and len(steps) >= 2 and steps[-2][1]:
                wrapper = steps[-2]
                steps = steps[:-1]
                last = wrapper
                obj = {
                    "_type": "ELEMENT",
                    "name": _dv_text(
                        child.get("localizedName") or child.get("name") or _humanize(child["id"])
                    ),
                    "archetype_node_id": wrapper[1],
                    "value": value,
                }
        container = parent_obj
        for step in steps[:-1]:
            container = ensure_intermediate(container, step)
        put(container, last[0], obj)

    def place_children(
        node: dict[str, Any], obj: dict[str, Any], es: list[_Entry], level: int
    ) -> None:
        groups = _child_groups(es, level)
        for child in node.get("children") or []:
            by_idx = groups.get(child["id"])
            if not by_idx:
                if child.get("rmType") in _EVENT_TYPES:
                    # EHRBase 2.x may leave out the event segment: look through it.
                    inner = {c["id"] for c in child.get("children") or []}
                    hits = [e for e in es if len(e.segs) > level and e.segs[level][0] in inner]
                    if hits:
                        attach(node, obj, child, hits, level)
                continue
            for idx in sorted(by_idx):
                attach(node, obj, child, by_idx[idx], level + 1)

    root_id = tree["id"]
    parsed.entries = _fold_composer_meta(parsed.entries, root_id)
    root_entries = [e for e in parsed.entries if e.segs[0][0] == root_id]
    if tree.get("rmType") != "COMPOSITION":
        warnings.append(f"Web Template root is '{tree.get('rmType')}', expected COMPOSITION")
    if not root_entries and parsed.entries:
        warnings.append(f"No FLAT path starts with the template's tree id '{root_id}'")

    comp: dict[str, Any] = {
        "_type": "COMPOSITION",
        "name": _dv_text(tree.get("localizedName") or tree.get("name") or _humanize(root_id)),
    }
    if tree.get("nodeId"):
        comp["archetype_node_id"] = tree["nodeId"]
    comp["archetype_details"] = {
        "_type": "ARCHETYPED",
        "archetype_id": {"_type": "ARCHETYPE_ID", "value": tree.get("nodeId")},
        "template_id": {"_type": "TEMPLATE_ID", "value": wt.get("templateId")},
        # EHRBase and Better still run RM 1.0.4
        "rm_version": "1.0.4",
    }
    for e in root_entries:
        if len(e.segs) == 1:
            e.used = True
    place_children(tree, comp, root_entries, 1)
    comp.setdefault("category", _dv_coded("event", "openehr", "433"))
    _apply_ctx(comp, parsed.ctx, warnings)

    unused = [e for e in parsed.entries if not e.used]
    if unused:
        shown = ", ".join(e.key for e in unused[:3]) + (", ..." if len(unused) > 3 else "")
        plural = "s" if len(unused) != 1 else ""
        warnings.append(f"{len(unused)} FLAT path{plural} did not match the Web Template: {shown}")
    if not ((comp.get("context") or {}).get("start_time") or {}).get("value"):
        warnings.append("No context/start_time (or ctx/time) given; the composition is incomplete")
    return FlatToCanonicalResult(comp, warnings, exact=True)


def _apply_ctx(comp: dict[str, Any], ctx: dict[str, Any], warnings: list[str]) -> None:
    """``ctx/*`` shortcuts (EHRBase/Better) fill gaps the tree keys left open.

    A node counts as a gap when it is missing or incomplete (for example a
    ``language|terminology`` key without a code); complete values are kept.
    """
    if ctx.get("language") and not (comp.get("language") or {}).get("code_string"):
        comp["language"] = _code_phrase("ISO_639-1", ctx["language"])
    if ctx.get("territory") and not (comp.get("territory") or {}).get("code_string"):
        comp["territory"] = _code_phrase("ISO_3166-1", ctx["territory"])
    if ctx.get("composer_name") or ctx.get("composer_id"):
        attrs: dict[str, Any] = {}
        if ctx.get("composer_name"):
            attrs["name"] = ctx["composer_name"]
        if ctx.get("composer_id"):
            attrs["id"] = ctx["composer_id"]
            for key in ("id_scheme", "id_namespace"):
                if ctx.get(key):
                    attrs[key] = ctx[key]
        party = _party_from_attrs(attrs) or {"_type": "PARTY_IDENTIFIED"}
        composer = comp.setdefault("composer", party)
        if "name" not in composer and "name" in party:
            composer["name"] = party["name"]
        if not composer.get("identifiers") and not composer.get("external_ref"):
            for key in ("identifiers", "external_ref"):
                if key in party:
                    composer[key] = party[key]
    if ctx.get("time") or ctx.get("end_time") or ctx.get("setting"):
        c = comp.setdefault("context", {"_type": "EVENT_CONTEXT"})
        if ctx.get("time") and not (c.get("start_time") or {}).get("value"):
            c["start_time"] = {"_type": "DV_DATE_TIME", "value": ctx["time"]}
        if ctx.get("end_time") and not (c.get("end_time") or {}).get("value"):
            c["end_time"] = {"_type": "DV_DATE_TIME", "value": ctx["end_time"]}
        if ctx.get("setting") and "setting" not in c:
            s = str(ctx["setting"])
            code = s if s.isdigit() else _SETTING_CODES.get(s.lower())
            if code:
                c["setting"] = _dv_coded(s, "openehr", code)
            else:
                warnings.append(f"Unknown ctx/setting '{s}'; use an openEHR setting code or label")


# ── Public API ──────────────────────────────────────────────────────


def flat_to_canonical(
    flat: dict[str, Any], web_template: dict[str, Any] | None = None
) -> FlatToCanonicalResult:
    """Convert a FLAT composition to canonical JSON.

    Args:
        flat: The FLAT composition (EHRBase 2.x or Better dialect; ``:0``
            indexes are optional, ``ctx/*`` keys are understood).
        web_template: The template's Web Template (as returned by the CDR, with
            or without a ``webTemplate`` wrapper). When given the composition is
            built exactly; otherwise a best-effort structure is guessed.

    Returns:
        A :class:`FlatToCanonicalResult` with the composition and any warnings
        (for example FLAT paths that did not match the template).

    Raises:
        ValueError: If ``web_template`` is not a Web Template (no ``tree``).
    """
    wt: dict[str, Any] | None = None
    if web_template is not None:
        wt = web_template.get("webTemplate") or web_template
        if not isinstance(wt.get("tree"), dict):
            raise ValueError('not a Web Template (missing "tree")')
    parsed = _parse_entries(flat)
    result = _build_from_template(wt, parsed) if wt else _build_guess(parsed)
    if parsed.skipped:
        plural = "s" if parsed.skipped != 1 else ""
        result.warnings.insert(0, f"{parsed.skipped} key{plural} with nested values ignored")
    return result
