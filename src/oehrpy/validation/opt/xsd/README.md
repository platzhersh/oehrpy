# Vendored openEHR XML schemas

These files are the official openEHR ITS-XML schemas, used by
`oehrpy.validation.opt.xsd_check` to validate OPT 1.4 templates.

- **Source:** <https://github.com/openEHR/specifications-ITS-XML>, `components/`
- **Commit:** `2ecff13aa3b62fd9f47758d47b6293ddf45ea65a`
- **Licence:** Apache License 2.0, © openEHR Foundation (the same licence as
  oehrpy; see the `LICENSE` file at the repository root)
- **Entry point:** `AM/Release-1.4/Template.xsd`. The other files are the ones
  it includes, directly or indirectly. The upstream folder layout is kept so
  the relative `xs:include` paths resolve.

| File | Upstream path |
|---|---|
| `AM/Release-1.4/Template.xsd` | `components/AM/Release-1.4/Template.xsd` |
| `AM/Release-1.4/OpenehrProfile.xsd` | `components/AM/Release-1.4/OpenehrProfile.xsd` |
| `AM/Release-1.4/Archetype.xsd` | `components/AM/Release-1.4/Archetype.xsd` |
| `AM/Release-1.4/Resource.xsd` | `components/AM/Release-1.4/Resource.xsd` |
| `RM/Release-1.1.0/Common.xsd` | `components/RM/Release-1.1.0/Common.xsd` |
| `RM/Release-1.1.0/DataTypes.xsd` | `components/RM/Release-1.1.0/DataTypes.xsd` |
| `RM/Release-1.1.0/DataStructures.xsd` | `components/RM/Release-1.1.0/DataStructures.xsd` |
| `BASE/Release-1.2.0/BaseTypes.xsd` | `components/BASE/Release-1.2.0/BaseTypes.xsd` |

## Not modified, but loaded with a different namespace

The files are byte-identical to upstream. Since 2019 (upstream commit
`1dead143`) they declare `http://schemas.openehr.org/v2`. OPT 1.4 files from
Archetype Designer, Ocean Template Designer and EHRBase still use
`http://schemas.openehr.org/v1`, so `xsd_check` swaps the namespace when
loading the schemas into memory.

## Differences from other OPT schemas

CaboLabs' `openEHR-OPT` XSD (used by the openEHR Toolkit) and Ocean's XSD
differ from these schemas in places, for example `default_values`,
`is_controlled`, `annotation` and `view`. One known case: these schemas use RM
1.1.0, where `DV_IDENTIFIER.issuer` is optional, so a `default_value` without
`issuer` passes here but fails in the openEHR Toolkit.

Upstream also accepts the legacy `match_negated` element on attributes (fixed
to `false`), which some tools still write, so those exports validate here.

## Updating

Fetch `Template.xsd` at the new commit, follow its `xs:include` chain, keep
the folder layout, update the commit above and run `pytest tests/test_opt_xsd.py`.
