"""Validation for openEHR compositions and templates.

Provides two validators:
- **FlatValidator**: Validates FLAT format compositions against Web Templates
- **OPTValidator**: Validates OPT 1.4 XML templates for well-formedness,
  semantic integrity, and FLAT path impact

Example (FLAT validation):
    >>> from oehrpy.validation import FlatValidator
    >>>
    >>> validator = FlatValidator.from_web_template(wt_json, platform="ehrbase")
    >>> result = validator.validate(flat_composition)
    >>> if not result.is_valid:
    ...     for error in result.errors:
    ...         print(f"{error.path}: {error.message}")

Example (OPT validation):
    >>> from oehrpy.validation import OPTValidator
    >>>
    >>> validator = OPTValidator()
    >>> result = validator.validate_file("template.opt")
    >>> if not result.is_valid:
    ...     for issue in result.errors:
    ...         print(f"[{issue.code}] {issue.message}")
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from oehrpy.serialization.flat import FlatStyle
from oehrpy.validation.opt import (
    OPTValidationError,
    OPTValidationIssue,
    OPTValidationResult,
    OPTValidator,
)
from oehrpy.validation.path_checker import (
    ValidationError,
    ValidationInfo,
    ValidationResult,
    validate_composition,
)
from oehrpy.validation.platforms import PlatformType, resolve_flat_style
from oehrpy.validation.web_template import (
    ParsedWebTemplate,
    WebTemplateNode,
    enumerate_valid_paths,
    parse_web_template,
)

if TYPE_CHECKING:
    from oehrpy.client.ehrbase import EHRBaseClient


class FlatValidator:
    """Validates FLAT format compositions against a Web Template.

    Use one of the factory methods to create an instance:

        validator = FlatValidator.from_web_template(wt_json, platform="ehrbase")
        result = validator.validate(flat_composition)
    """

    def __init__(
        self,
        parsed: ParsedWebTemplate,
        platform: PlatformType = "ehrbase",
        flat_style: FlatStyle | None = None,
    ) -> None:
        self._parsed = parsed
        self._platform = platform
        self._flat_style: FlatStyle = resolve_flat_style(platform, flat_style)
        self._valid_paths = enumerate_valid_paths(parsed, platform, self._flat_style)

    @classmethod
    def from_web_template(
        cls,
        web_template: dict[str, Any],
        platform: PlatformType = "ehrbase",
        flat_style: FlatStyle | None = None,
    ) -> FlatValidator:
        """Create a validator from a Web Template JSON dict.

        Args:
            web_template: The Web Template JSON (must contain a "tree" key).
            platform: CDR platform dialect ("ehrbase" or "better").
            flat_style: ``"indexed"`` (``node:0/...``) or ``"unindexed"``
                (EHRBase 2.x). Defaults to the platform's style.
        """
        parsed = parse_web_template(web_template)
        return cls(parsed=parsed, platform=platform, flat_style=flat_style)

    @classmethod
    async def from_ehrbase(
        cls,
        client: EHRBaseClient,
        template_id: str,
        platform: PlatformType = "ehrbase",
        flat_style: FlatStyle | None = None,
    ) -> FlatValidator:
        """Create a validator by fetching a Web Template from EHRBase.

        Uses :meth:`EHRBaseClient.get_web_template` which requests the Web
        Template JSON format (``Accept: application/openehr.wt+json``) and
        caches the result (see ADR-0005).

        Args:
            client: An EHRBaseClient instance.
            template_id: The template ID to fetch.
            platform: CDR platform dialect.
            flat_style: FLAT path style; defaults to the client's ``flat_style``.
        """
        web_template = await client.get_web_template(template_id)
        return cls.from_web_template(
            web_template,
            platform=platform,
            flat_style=flat_style if flat_style is not None else client.flat_style,
        )

    @property
    def template_id(self) -> str:
        """The template ID from the Web Template."""
        return self._parsed.template_id

    @property
    def tree_id(self) -> str:
        """The tree root ID (composition prefix)."""
        return self._parsed.tree_id

    @property
    def platform(self) -> PlatformType:
        """The CDR platform dialect."""
        return self._platform

    @property
    def flat_style(self) -> FlatStyle:
        """The FLAT path style (``indexed`` or ``unindexed``)."""
        return self._flat_style

    @property
    def valid_paths(self) -> list[str]:
        """All valid FLAT paths for this template and platform."""
        return list(self._valid_paths)

    def validate(self, flat_composition: dict[str, object]) -> ValidationResult:
        """Validate a FLAT composition dict.

        Args:
            flat_composition: A dict mapping FLAT paths to values.

        Returns:
            A ValidationResult with errors and warnings.
        """
        return validate_composition(
            flat_composition, self._parsed, self._platform, self._flat_style
        )


__all__ = [
    # OPT validation
    "OPTValidationError",
    "OPTValidationIssue",
    "OPTValidationResult",
    "OPTValidator",
    # FLAT validation
    "FlatValidator",
    "ParsedWebTemplate",
    "ValidationError",
    "ValidationInfo",
    "ValidationResult",
    "WebTemplateNode",
    "enumerate_valid_paths",
    "parse_web_template",
]
