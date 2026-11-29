"""Required composition-level fields for FLAT format validation."""

from __future__ import annotations

# Each group represents a set of fields where at least one must be present
# to satisfy the requirement. Groups are checked independently.
REQUIRED_FIELD_GROUPS: list[list[str]] = [
    ["category|code"],
    ["category|value"],
    ["category|terminology"],
    ["language|code"],
    ["language|terminology"],
    ["territory|code"],
    ["territory|terminology"],
    ["composer|name"],
    ["context/start_time"],
    ["context/setting|code"],
    ["context/setting|value"],
    ["context/setting|terminology"],
]

# Fields the CDR fills in from ``ctx/`` shorthand keys. Each entry maps a
# required field to the ctx/ keys of which one satisfies it. An empty tuple
# means the server supplies a default for any composition using ctx/ shorthand
# (category from the template, start time "now", setting "other care").
CTX_SATISFIES: dict[str, tuple[str, ...]] = {
    "category|code": (),
    "category|value": (),
    "category|terminology": (),
    "language|code": ("ctx/language",),
    "language|terminology": ("ctx/language",),
    "territory|code": ("ctx/territory",),
    "territory|terminology": ("ctx/territory",),
    "composer|name": ("ctx/composer_name", "ctx/composer_id", "ctx/composer_self"),
    "context/start_time": (),
    "context/setting|code": (),
    "context/setting|value": (),
    "context/setting|terminology": (),
}

# Optional RM attributes addressed with a leading underscore. They are not part
# of the Web Template tree, but may be appended to any node that is. The content
# below these segments is not validated.
RM_ATTRIBUTE_SEGMENTS: frozenset[str] = frozenset(
    {
        "_end_time",
        "_feeder_audit",
        "_health_care_facility",
        "_instruction_details",
        "_link",
        "_location",
        "_mapping",
        "_name",
        "_normal_range",
        "_null_flavour",
        "_other_participation",
        "_other_reference_ranges",
        "_participation",
        "_provider",
        "_subject",
        "_uid",
        "_wf_definition",
        "_work_flow_id",
    }
)

# Suffixes of DV_ORDERED and DV_QUANTIFIED, shared by several data types
_ORDERED = ["|normal_status"]
_QUANTIFIED = [*_ORDERED, "|magnitude_status"]

# Types whose value goes on the bare path but which still accept the status
# suffixes. These are valid in a composition without being enumerated as paths.
BARE_VALUE_STATUS_TYPES: frozenset[str] = frozenset(
    {"DV_DATE_TIME", "DV_DATE", "DV_TIME", "DV_DURATION"}
)
STATUS_SUFFIXES: frozenset[str] = frozenset({"normal_status", "magnitude_status"})

# Valid suffixes per RM data type.
# An empty list means the path itself (no suffix) is the only enumerated form.
VALID_SUFFIXES: dict[str, list[str]] = {
    "DV_QUANTITY": ["|magnitude", "|unit", "|precision", "|normal_range", *_QUANTIFIED],
    "DV_CODED_TEXT": ["|value", "|code", "|terminology", "|preferred_term"],
    "DV_TEXT": ["|value"],
    "DV_DATE_TIME": [],
    "DV_DATE": [],
    "DV_TIME": [],
    "DV_BOOLEAN": [],
    "DV_COUNT": ["|magnitude", "|accuracy", "|accuracy_is_percent", *_QUANTIFIED],
    "DV_ORDINAL": ["|value", "|code", "|terminology", "|ordinal", *_ORDERED],
    "DV_SCALE": ["|value", "|code", "|terminology", "|symbol_value", *_ORDERED],
    "DV_PROPORTION": ["|numerator", "|denominator", "|type", "|precision", *_QUANTIFIED],
    "DV_DURATION": [],
    "DV_IDENTIFIER": ["|id", "|type", "|issuer", "|assigner"],
    "DV_URI": [],
    "DV_EHR_URI": [],
    "DV_MULTIMEDIA": ["|mediatype", "|alternatetext", "|uri", "|size"],
    "DV_PARSABLE": ["|value", "|formalism"],
    "CODE_PHRASE": ["|code", "|terminology"],
    "PARTY_IDENTIFIED": ["|name", "|id"],
    "PARTY_RELATED": ["|name", "|id", "|relationship"],
    "PARTY_SELF": [],
}

# Structural RM types that are not leaf data types —
# paths through these are intermediate, not validated for suffixes.
STRUCTURAL_RM_TYPES: set[str] = {
    "COMPOSITION",
    "SECTION",
    "OBSERVATION",
    "EVALUATION",
    "INSTRUCTION",
    "ACTION",
    "ADMIN_ENTRY",
    "CLUSTER",
    "HISTORY",
    "EVENT",
    "POINT_EVENT",
    "INTERVAL_EVENT",
    "ITEM_TREE",
    "ITEM_LIST",
    "ITEM_SINGLE",
    "ITEM_TABLE",
    "ELEMENT",
    "EVENT_CONTEXT",
    "ACTIVITY",
    "ISM_TRANSITION",
    "INSTRUCTION_DETAILS",
}
