# Differential testing: OPT validator vs EHRBase

The OPT validator is offline and heuristic. The only real test of a template
is whether a CDR accepts it. This harness measures how often the two agree.

For each OPT it runs `OPTValidator` (any error = "oehrpy rejects"), uploads the
file to EHRBase (2xx = "EHRBase accepts"), deletes it again through the admin
API, and sorts the result into:

| Outcome | Meaning |
|---|---|
| `agree_accept` / `agree_reject` | Both say the same |
| `false_positive` | oehrpy reports an error, EHRBase accepts the template |
| `false_negative` | oehrpy passes it, EHRBase rejects it |
| `inconclusive` | EHRBase answered 409: a template with that ID was already stored |

## Cases

- **Corpus:** the 63 real OPTs in `ehrbase/openEHR_SDK`'s `test-data`
  (Apache-2.0), from several tools and projects (GECCO, IDCR, IPS, eREACT,
  RIPPLE, …), some deliberately broken. They are not committed:
  `manifest.json` pins the SDK commit and each file's SHA-256, and
  `corpus.py` downloads them once into `.cache/opt-corpus/` (gitignored).
- **Synthetic:** the invalid-OPT cases of the openEHR
  [Platform Conformance Test Schedule](https://specifications.openehr.org/releases/CNF/latest/platform_test_schedule.html)
  (`I_DEFINITION_ADL14.validate_opt()`), generated from
  `tests/fixtures/vital_signs.opt` by `synthetic.py`. The report also shows
  what the schedule expects, so a CDR's own deviations are visible.

## Running

Needs Docker and network access for the first corpus download.

Use a throwaway stack under its own Compose project, so the run starts with
an empty database and never touches your usual local EHRBase data. EHRBase
accepts an OPT with an empty `template_id` and stores it under an empty ID,
which can't be deleted again; on a reused database that leftover turns later
runs of that case into `inconclusive`.

```bash
docker compose -p oehrpy-differential up -d --wait postgres ehrbase   # admin API on
python -m tests.differential.run               # report: .cache/opt-differential/report.md
docker compose -p oehrpy-differential down -v  # remove the stack and its data
python -m tests.differential.run --no-corpus   # synthetic cases only
python -m tests.differential.run --no-xsd      # without the XSD schema check
python -m tests.differential.corpus --rebuild <sdk-commit>   # pin a newer corpus
```

Connection settings come from `--ehrbase-url`, `--user`, … or the same
`EHRBASE_*` environment variables as the integration tests. The offline parts
(case generation, hash checks, classification, report) are covered by
`tests/test_differential_harness.py`, which runs in normal CI.

## Results, 2026-12-05

EHRBase 2.26.0 on a fresh stack, oehrpy `main` at `698966d` (0.18.3 plus
#123), corpus at SDK commit `eedf9fe`. 74 cases in about 4 seconds.

| Outcome | Count |
|---|---|
| agree_accept | 60 |
| agree_reject | 6 |
| false_positive | 6 |
| false_negative | 2 |
| inconclusive | 0 |

**False positives (oehrpy errors, EHRBase accepts):**

- Synthetic `empty_template_id`, `MISSING_TEMPLATE_ID`: EHRBase accepts an
  empty `template_id`, which the conformance schedule says it must reject.
  oehrpy is right here; see below.

- `RIPPLE-Conformance Test.opt`, `DUPLICATE_NODE_ID`: an original node with
  no name constraint next to a renamed clone ("Request" and "Request #3"). They
  can be told apart: the original's name is its term text. The rule should
  compare effective names, not require a name constraint on every copy.
- `conformance_ehrbase.de.v0.opt`, `test-ism.vitagroup.de.v1.opt`,
  `INVALID_ARCHETYPE_ID_FORMAT`: the check scans every `<value>`, so it reads
  the *template* ID (`conformance-ehrbase.de.v0`) as a malformed archetype ID.
- `single_event.opt`, `stationärer_versorgungsfall.opt`,
  `INVALID_TEMPLATE_ID_FORMAT`: template IDs with umlauts (`Körpergröße`).
  EHRBase accepts non-ASCII template IDs; the check allows ASCII only.

**False negatives (oehrpy passes, EHRBase rejects):**

- Synthetic `missing_definition`: there is no check for a missing
  `<definition>`. EHRBase: "Supplied template has nil or empty definition".
- `unsupported_data_type_dv_scale.opt`: EHRBase 2.26 does not support
  `DV_SCALE` (an RM 1.1.0 type). A vendor limitation, not invalid RM.

**EHRBase vs the conformance schedule.** EHRBase 2.26.0 accepts three OPTs
the schedule says a CDR must reject: an empty `template_id`, a repeated
`concept`, and a repeated `template_id`. It stores the empty-ID template
under an empty ID that can't be deleted again. An OPT with no top-level
`template_id` makes it fail with HTTP 500 instead of a 400. oehrpy flags the
empty `template_id`, which counts as a false positive above even though
oehrpy follows the schedule. The repeated elements are caught by the XSD check
([#124](https://github.com/platzhersh/oehrpy/pull/124)).

**XSD check ([#124](https://github.com/platzhersh/oehrpy/pull/124)) on the corpus.** 8 of the 63 templates get `XSD_VIOLATION`
warnings (28 in total). 25 of them are one Archetype Designer pattern:
`<constraints>` children that hold only a `<default_value>`, without the
`rm_type_name`, `occurrences` and `node_id` the schema requires. EHRBase
accepts these. The XSD findings are warnings, so they don't change the
counts above.

**#123 measured.** With the duplicate-node rule from before #123, the same run
has 13 more false positives, all `DUPLICATE_NODE_ID` on renamed clones.

**After the validator fixes ([#126](https://github.com/platzhersh/oehrpy/pull/126)).** Same corpus, fresh stack: 65
agree_accept, 7 agree_reject, 1 false positive (the empty `template_id`
above), 1 false negative (`DV_SCALE`), 0 inconclusive. Exactly the six cases
listed above changed outcome.

**RM model checks.** Three more synthetic cases (`unknown_rm_attribute`,
`wrong_child_type`, `wrong_attribute_kind`) break the RM, not the conformance
schedule, so "reject" is what the RM says. EHRBase 2.26.0 accepts all three,
including a `CLUSTER` where a `DV_TEXT` belongs. That is why the BMM-based
checks (`UNKNOWN_RM_ATTRIBUTE`, `INVALID_ATTRIBUTE_CHILD_TYPE`,
`ATTRIBUTE_KIND_MISMATCH`) are warnings. Run on the corpus they report 10
issues in 2 templates, all `UNKNOWN_RM_ATTRIBUTE`: nine `ISM_TRANSITION.name`
(the RM class has no `name`) and one `ELEMENT.null_flavor`
(a typo for `null_flavour`). No type or kind mismatches. With
`INVALID_ATTRIBUTE_CHILD_TYPE` first set to error, `wrong_child_type` was a
false positive against EHRBase; that decided the severity.

**Value-constraint checks.** The synthetic `inverted_range` case (a
`DV_QUANTITY` magnitude of 300..200) is accepted by EHRBase 2.26.0, so
`INVALID_RANGE` and the other value checks are warnings. On the corpus they
report nothing: no inverted ranges, repeated units, bad patterns or repeated
ordinal symbols. Repeated ordinal *values* are not reported; eREACT templates
repeat them on purpose. Not checked: `ac`-codes and `constraint_bindings` (no
corpus template uses them) and unit/property consistency (needs a UCUM table).
