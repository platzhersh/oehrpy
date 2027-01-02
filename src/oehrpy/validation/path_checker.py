"""Path validation logic and suffix checking."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from oehrpy.serialization.flat import FlatStyle
from oehrpy.validation.platforms import PlatformType, resolve_flat_style
from oehrpy.validation.required_fields import (
    BARE_VALUE_STATUS_TYPES,
    CTX_SATISFIES,
    REQUIRED_FIELD_GROUPS,
    RM_ATTRIBUTE_SEGMENTS,
    STATUS_SUFFIXES,
    VALID_SUFFIXES,
)
from oehrpy.validation.suggestions import suggest_path, suggest_segment
from oehrpy.validation.web_template import ParsedWebTemplate, enumerate_valid_paths

ErrorType = Literal["unknown_path", "wrong_suffix", "missing_required", "index_mismatch"]

_SIMSDT_SPEC_URL = (
    "https://specifications.openehr.org/releases/ITS-REST/latest/simplified_data_template.html"
)

# Static allowlist of ctx/ shorthand keys defined in the openEHR simSDT specification.
# These are resolved by the CDR at ingest time and are not part of the Web Template tree.
_CTX_ALLOWED_BASES: frozenset[str] = frozenset(
    {
        "ctx/language",
        "ctx/territory",
        "ctx/composer_name",
        "ctx/composer_id",
        "ctx/id_scheme",
        "ctx/id_namespace",
        "ctx/time",
        "ctx/end_time",
        "ctx/history_origin",
        "ctx/health_care_facility",
        "ctx/participation_name",
        "ctx/participation_function",
        "ctx/participation_mode",
        "ctx/participation_id",
        "ctx/setting",
        "ctx/category",
        "ctx/composer_self",
        "ctx/healthcare_facility",
        "ctx/location",
        "ctx/provider_name",
        "ctx/provider_id",
        "ctx/participation_identifiers",
        "ctx/action_time",
        "ctx/action_ism_transition_current_state",
        "ctx/instruction_narrative",
        "ctx/activity_timing",
        "ctx/tags",
        "ctx/workflow_id",
    }
)


def _is_valid_ctx_path(path: str) -> bool:
    """Return True if *path* is a known ctx/ shorthand.

    ``|attribute`` suffixes and ``:N`` indices (repeated participations) are
    ignored.
    """
    base = _strip_indices(path.split("|")[0])
    return base in _CTX_ALLOWED_BASES


def _indices_fit(path: str, parsed: ParsedWebTemplate) -> bool:
    """Whether every ``:N`` in *path* is on a repeatable node.

    In indexed style any such index is optional, so partly indexed paths are
    fine. A path through a node that is not in the template does not fit.
    """
    segments = path.split("/")
    for end in range(1, len(segments) + 1):
        node = parsed.get_node(_strip_indices("/".join(segments[:end])))
        if node is None:
            return False
        if re.search(r":\d+$", segments[end - 1]) and not node.is_multi_occurrence:
            return False
    return True


def _is_rm_attribute_path(path: str, parsed: ParsedWebTemplate, flat_style: FlatStyle) -> bool:
    """Whether *path* sets an underscore RM attribute on a node of the template.

    E.g. ``<node>/_null_flavour|code``. The node before the first underscore
    segment must exist, may only be indexed where it is repeatable, and the
    segment must be a known RM attribute. Anything below it is accepted as is.
    """
    segments = path.split("|")[0].split("/")
    for i, segment in enumerate(segments):
        if not segment.startswith("_"):
            continue
        if i == 0 or re.sub(r":\d+$", "", segment) not in RM_ATTRIBUTE_SEGMENTS:
            return False
        node_path = "/".join(segments[:i])
        if flat_style == "indexed":
            return _indices_fit(node_path, parsed)
        # Unindexed style takes indices on repeatable nodes only
        return parsed.get_node(_strip_indices(node_path)) is not None and (
            ":" not in node_path or _indices_fit(node_path, parsed)
        )
    return False


@dataclass
class ValidationError:
    """A single validation error or warning."""

    path: str
    error_type: ErrorType
    message: str
    suggestion: str | None = None
    valid_alternatives: list[str] = field(default_factory=list)


@dataclass
class ValidationInfo:
    """An informational note (not an error or warning)."""

    message: str


@dataclass
class ValidationResult:
    """Result of validating a FLAT composition."""

    is_valid: bool
    errors: list[ValidationError]
    warnings: list[ValidationError]
    info: list[ValidationInfo]
    platform: PlatformType
    template_id: str
    valid_path_count: int
    checked_path_count: int


def _strip_indices(path: str) -> str:
    """Remove the :N index notations that end a path segment."""
    return re.sub(r":\d+(?=[/|]|$)", "", path)


def _strip_node_indices(path: str) -> str:
    """Strip :N from the node part only; the |suffix is left unchanged."""
    base, pipe, suffix = path.partition("|")
    return _strip_indices(base) + pipe + suffix


def _check_index_issues(
    path: str,
    flat_style: FlatStyle,
    valid_path_set: set[str],
) -> ValidationError | None:
    """Check if the error is due to index notation mismatch."""
    if flat_style == "unindexed" and re.search(r":\d+", path):
        # Try removing indices
        stripped = _strip_indices(path)
        if stripped in valid_path_set:
            return ValidationError(
                path=path,
                error_type="index_mismatch",
                message=(
                    "The unindexed FLAT style (EHRBase 2.x) does not use index "
                    "notation (:0) for single-occurrence items. Remove the index."
                ),
                suggestion=stripped,
            )

    if flat_style == "indexed" and not re.search(r":\d+", path):
        # Try adding :0 to segments
        # This is a heuristic — try the last segment
        parts = path.split("|")
        base = parts[0]
        suffix = "|" + parts[1] if len(parts) > 1 else ""
        segments = base.split("/")
        for i in range(len(segments) - 1, 0, -1):
            indexed = segments.copy()
            indexed[i] = indexed[i] + ":0"
            candidate = "/".join(indexed) + suffix
            if candidate in valid_path_set:
                return ValidationError(
                    path=path,
                    error_type="index_mismatch",
                    message="This path matches the template only with a :0 index.",
                    suggestion=candidate,
                )

    return None


def _check_any_event_issue(path: str, platform: PlatformType) -> str | None:
    """Check if the path uses /any_event/ which EHRBase 2.x doesn't use."""
    if platform == "ehrbase" and "/any_event" in path:
        return "EHRBase 2.x does not include /any_event/ in FLAT paths. Use direct paths."
    return None


def _check_suffix_issue(
    path: str,
    parsed: ParsedWebTemplate,
) -> ValidationError | None:
    """Check if the path has a wrong suffix for its RM data type."""
    if "|" not in path:
        return None

    base_path, suffix = path.rsplit("|", 1)
    suffix_with_pipe = "|" + suffix

    # Strip indices from base path for node lookup
    lookup_path = _strip_indices(base_path)

    node = parsed.get_node(lookup_path)
    if node is None:
        # Also try the raw base_path
        node = parsed.get_node(base_path)
    if node is None:
        return None

    valid = VALID_SUFFIXES.get(node.rm_type)
    if valid is None:
        return None

    if not valid:
        # This type takes no suffix
        return ValidationError(
            path=path,
            error_type="wrong_suffix",
            message=f"{node.rm_type} does not accept any suffix. Use the bare path.",
            suggestion=base_path,
            valid_alternatives=[base_path],
        )

    if suffix_with_pipe not in valid:
        alternatives = [base_path + s for s in valid]
        valid_suffix_str = ", ".join(valid)
        return ValidationError(
            path=path,
            error_type="wrong_suffix",
            message=(
                f"Invalid suffix '|{suffix}' for {node.rm_type}. Valid suffixes: {valid_suffix_str}"
            ),
            suggestion=alternatives[0] if alternatives else None,
            valid_alternatives=alternatives,
        )

    return None


def _fits_siblings(path: str, keys: list[str], parsed: ParsedWebTemplate) -> list[str]:
    """Rank the siblings that the unknown last segment of *path* could stand for.

    A renamed node often shares no letters with its old name, so string
    similarity alone picks the wrong sibling. A sibling only qualifies if it
    is a data value that accepts every suffix the composition uses under the
    unknown segment, and if moving *path* to it would not overwrite a key that
    is already there. Similar names come first. A dissimilar one is returned
    only when it is the single sibling that qualifies and there are suffixes to
    go by.
    """
    base = path.partition("|")[0]
    parent, slash, segment = base.rpartition("/")
    node = parsed.get_node(_strip_indices(parent))
    if not slash or node is None:
        return []
    segment = _strip_indices(segment)
    if any(child.id == segment for child in node.children):
        return []

    # Every ending the composition writes under the unknown node ("" for a bare
    # key). All of its keys are judged by the same set, so they get one answer.
    endings = {
        "".join(key.partition("|")[1:])
        for key in keys
        if _strip_indices(key.partition("|")[0]) == _strip_indices(base)
    }
    used_suffixes = endings - {""}
    present = {_strip_last_index(key) for key in keys}

    fitting = [
        child.id
        for child in node.children
        if child.is_leaf
        and used_suffixes <= set(VALID_SUFFIXES.get(child.rm_type) or [])
        and (
            child.is_multi_occurrence
            or not any(f"{parent}/{child.id}{ending}" in present for ending in endings)
        )
    ]
    similar = suggest_segment(segment, fitting)
    if similar:
        return similar
    return fitting if used_suffixes and len(fitting) == 1 else []


def _strip_last_index(path: str) -> str:
    """Remove the :N of the last node segment, keeping the parents' indices."""
    base, pipe, suffix = path.partition("|")
    return re.sub(r":\d+$", "", base) + pipe + suffix


def _check_renamed_segment(
    path: str,
    parsed: ParsedWebTemplate,
) -> tuple[str | None, str | None]:
    """Check if a path segment matches a renamed node's original name.

    Returns:
        A tuple of (message, suggested_fix_path) or (None, None).
    """
    # Strip suffix for segment analysis
    base_path = path.split("|")[0]
    base_path_clean = _strip_indices(base_path)
    segments = base_path_clean.split("/")
    suffix_part = "|" + path.split("|")[1] if "|" in path else ""

    from oehrpy.validation.web_template import _slugify

    for node in parsed.nodes.values():
        if node.original_name is None:
            continue
        original_slug = _slugify(node.original_name)
        # Also check individual words from the original name
        original_words = [_slugify(w) for w in re.split(r"[\s/]+", node.original_name) if w]
        for i, segment in enumerate(segments):
            if segment == original_slug or segment in original_words:
                message = (
                    f"Node was renamed in this template. "
                    f'Original name "{node.original_name}" is now "{node.id}".'
                )
                # Build the corrected path by replacing the renamed segment
                fixed_segments = segments.copy()
                fixed_segments[i] = node.id
                fixed_path = "/".join(fixed_segments) + suffix_part
                return message, fixed_path

    return None, None


def _is_modifier_path(
    path: str,
    parsed: ParsedWebTemplate,
    flat_style: FlatStyle,
    valid_path_set: set[str],
) -> bool:
    """Whether *path* uses a suffix that is valid but not enumerated.

    ``|raw`` replaces any data value with canonical JSON; the status suffixes
    also apply to types whose value sits on the bare path.
    """
    base, _, suffix = path.partition("|")
    if base not in valid_path_set and not (
        _strip_indices(base) in valid_path_set
        and (flat_style == "indexed" or not re.search(r":0+(?=/|$)", base))
    ):
        return False
    if ":" in base and not _indices_fit(base, parsed):
        return False
    if suffix == "raw":
        return True
    node = parsed.get_node(_strip_indices(base))
    return (
        node is not None and node.rm_type in BARE_VALUE_STATUS_TYPES and suffix in STATUS_SUFFIXES
    )


def _satisfied_by_ctx(required_field: str, flat_keys: set[str]) -> bool:
    """Whether ctx/ shorthand (explicit or server default) covers a required field."""
    ctx_keys = CTX_SATISFIES.get(required_field)
    if ctx_keys is None:
        return False
    return not ctx_keys or any(key.split("|")[0] in ctx_keys for key in flat_keys)


def validate_composition(
    flat_composition: dict[str, object],
    parsed: ParsedWebTemplate,
    platform: PlatformType = "ehrbase",
    flat_style: FlatStyle | None = None,
) -> ValidationResult:
    """Validate a FLAT composition against a parsed Web Template.

    Args:
        flat_composition: The FLAT format composition dict (path -> value).
        parsed: The parsed Web Template.
        platform: The CDR platform dialect.
        flat_style: ``"indexed"`` or ``"unindexed"``; defaults to the
            platform's style.

    Returns:
        A ValidationResult with errors and warnings.
    """
    style = resolve_flat_style(platform, flat_style)
    valid_paths = enumerate_valid_paths(parsed, platform, style)
    valid_path_set = set(valid_paths)

    errors: list[ValidationError] = []
    warnings: list[ValidationError] = []
    info: list[ValidationInfo] = []
    checked_count = 0
    has_ctx_keys = False

    for path in flat_composition:
        checked_count += 1

        # Handle ctx/ shorthand paths (not in the Web Template tree)
        if path.startswith("ctx/"):
            has_ctx_keys = True
            if not _is_valid_ctx_path(path):
                warnings.append(
                    ValidationError(
                        path=path,
                        error_type="unknown_path",
                        message="Unknown ctx/ shorthand",
                    )
                )
            continue

        if path in valid_path_set:
            continue

        # Indexed style: indices are optional and may be any :N on repeatable
        # nodes. Unindexed style omits :0 but still uses :1, :2, ... to address
        # further occurrences of a repeatable node.
        base_path = path.split("|")[0]
        if (
            _strip_node_indices(path) in valid_path_set
            and _indices_fit(base_path, parsed)
            and (style == "indexed" or not re.search(r":0+(?=/|$)", base_path))
        ):
            continue

        if _is_rm_attribute_path(path, parsed, style) or _is_modifier_path(
            path, parsed, style, valid_path_set
        ):
            continue

        # Try to diagnose WHY it's invalid, in order of specificity

        # 1. Check for index notation mismatch
        index_error = _check_index_issues(path, style, valid_path_set)
        if index_error is not None:
            errors.append(index_error)
            continue

        # 2. Check for /any_event/ usage on EHRBase
        any_event_msg = _check_any_event_issue(path, platform)
        if any_event_msg is not None:
            suggestion_paths = suggest_path(path, valid_paths)
            errors.append(
                ValidationError(
                    path=path,
                    error_type="unknown_path",
                    message=any_event_msg,
                    suggestion=suggestion_paths[0] if suggestion_paths else None,
                )
            )
            continue

        # 3. Check for wrong data type suffix
        suffix_error = _check_suffix_issue(path, parsed)
        if suffix_error is not None:
            errors.append(suffix_error)
            continue

        # 4. Check if this is a renamed node
        rename_msg, rename_fix = _check_renamed_segment(path, parsed)
        message = rename_msg or "Path not found in Web Template."

        # 5. Find suggestions — prefer rename-derived fix, then segment-level,
        # then full-path fuzzy matching.
        suggestions: list[str] = []

        if rename_fix:
            suggestions = [rename_fix]
        else:
            base = path.split("|")[0]
            base = _strip_indices(base)
            segments = base.split("/")
            suffix_part = "|" + path.split("|")[1] if "|" in path else ""

            if len(segments) > 1:
                parent_path = "/".join(segments[:-1])
                valid_children = parsed.get_children_ids(parent_path)
                if valid_children:
                    seg_suggestions = _fits_siblings(
                        path, list(flat_composition), parsed
                    ) or suggest_segment(segments[-1], valid_children)
                    if seg_suggestions:
                        suggestions = [
                            "/".join(segments[:-1]) + "/" + s + suffix_part for s in seg_suggestions
                        ]

            if not suggestions:
                suggestions = suggest_path(path, valid_paths)

        errors.append(
            ValidationError(
                path=path,
                error_type="unknown_path",
                message=message,
                suggestion=suggestions[0] if suggestions else None,
                valid_alternatives=suggestions,
            )
        )

    # Check required fields
    flat_keys = set(flat_composition.keys())
    for group in REQUIRED_FIELD_GROUPS:
        found = any(f"{parsed.tree_id}/{f}" in flat_keys for f in group)
        if not found and has_ctx_keys:
            found = any(_satisfied_by_ctx(f, flat_keys) for f in group)
        if not found:
            full_path = f"{parsed.tree_id}/{group[0]}"
            warnings.append(
                ValidationError(
                    path=full_path,
                    error_type="missing_required",
                    message="Required composition field is missing.",
                )
            )

    if has_ctx_keys:
        info.append(
            ValidationInfo(
                message=(
                    "Composition contains ctx/ shorthand keys defined by the openEHR "
                    f"simSDT specification: {_SIMSDT_SPEC_URL}"
                )
            )
        )

    is_valid = len(errors) == 0

    return ValidationResult(
        is_valid=is_valid,
        errors=errors,
        warnings=warnings,
        info=info,
        platform=platform,
        template_id=parsed.template_id,
        valid_path_count=len(valid_paths),
        checked_path_count=checked_count,
    )
