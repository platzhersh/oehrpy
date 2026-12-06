# Vendored openEHR BMM files

The machine-readable openEHR Reference Model, used by
`oehrpy.validation.opt.bmm` to check template attributes and their child
types (`UNKNOWN_RM_ATTRIBUTE`, `INVALID_ATTRIBUTE_CHILD_TYPE`,
`ATTRIBUTE_KIND_MISMATCH`).

- **Source:** <https://github.com/openEHR/specifications-ITS-BMM>, `components/`
- **Commit:** `1c67840603911a4e8a3e5ec74cd1593b76ce0e3d`
- **Licence:** Apache License 2.0, © openEHR Foundation (the same licence as oehrpy)

| File | Upstream path |
|---|---|
| `openehr_rm_1.1.0.bmm.json` | `components/RM/json/openehr_rm_1.1.0.bmm.json` |
| `openehr_base_1.2.0.bmm.json` | `components/BASE/json/openehr_base_1.2.0.bmm.json` |

The files are unmodified. RM 1.1.0 includes BASE 1.2.0.

## What the validator reads

Only `class_definitions`: each class's `ancestors`, `properties` (single,
container, generic) and argument-less `functions`.

## Known gaps in the files

- `Interval` (parent of `DV_INTERVAL`) is not in BASE 1.2.0. Its six properties
  are listed in `bmm.py` (`_SUPPLEMENTARY_PROPERTIES`).
- Other unresolved ancestors (`Any`, `Ordered`, the `Iso8601_*` types) carry no
  properties a template constrains.
- Argument-less functions count as attributes. Tools constrain
  `DV_PROPORTION.is_integral` and `EVENT.offset` even though they are functions
  in the RM.
