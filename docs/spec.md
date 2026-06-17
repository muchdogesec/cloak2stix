# cloak2stix Specification

## Purpose

`cloak2stix` converts the public [CLOAK](https://github.com/Mickinthemiddle/CLOAK) framework dataset into STIX 2.1 objects.

The primary deliverable is a deterministic STIX export that can be consumed by the ATT&CK Navigator for matrix-style exploration of CLOAK tactics, techniques, and sub-techniques.

The immediate goals are to:

1. Read the canonical CLOAK source dataset.
2. Normalize its hierarchy and metadata.
3. Emit stable STIX 2.1 objects and bundle files.
4. Preserve ATT&CK Navigator compatibility for the matrix portion of the framework.
5. Preserve provenance back to the original CLOAK records.

## Reference Inputs

### Upstream project

Primary upstream source:

- `https://github.com/Mickinthemiddle/CLOAK`

Current observed source files of interest:

- `concealment-data.json`: canonical framework content
- `README.md`: framework description and semantics
- `Changelog.md`: release history and dataset evolution

### Current CLOAK dataset shape

Observed in `concealment-data.json`:

- 13 tactics
- 129 techniques
- 751 sub-techniques
- 691 procedures

Observed hierarchy:

- Tactic
- Technique
- Sub-technique
- Procedure

Observed object fields by level:

- Tactic: `id`, `name`, `description`, `type`, `techniques`
- Technique: `id`, `name`, `description`, `type`, `subtechniques`, `procedures`
- Sub-technique: `id`, `name`, `description`, `type`, `procedures`
- Procedure: `id`, `name`, `description`, `type`

## Design Goals

- Produce deterministic output: the same CLOAK input yields the same STIX IDs.
- Keep the matrix model ATT&CK Navigator compatible.
- Minimize custom STIX where standard STIX 2.1 expresses the data well.
- Preserve enough provenance to trace every STIX object back to CLOAK.
- Support full regeneration on every run.
- Leave room for future CLOAK releases without redesigning the exporter.

## Non-Goals

- Building a web UI.
- Editing or validating the upstream CLOAK project itself.
- Inferring hidden semantics not present in the source dataset.
- Solving every downstream use case in the first version.

## Repository Shape

Recommended initial layout:

```text
cloak2stix/
  README.md
  requirements.txt
  cloak2stix.py
  CLOAK_VERSION
  docs/
    spec.md
  src/
    common.py
    identity.py
    marking_definition.py
    collection.py
    matrix.py
    tactic.py
    technique.py
    procedure.py
    relationship.py
    source.py
    normalize.py
    bundle.py
    helpers/
      file.py
      utils.py
  stix2_objects/
```

## Source Acquisition

### Canonical source

Version 1 should ingest:

- `concealment-data.json`

### Acquisition modes

The implementation should support:

1. Local file mode
2. Remote fetch mode

Recommended CLI behavior:

```shell
python3 cloak2stix.py
python3 cloak2stix.py --input concealment-data.json
python3 cloak2stix.py --input-url https://raw.githubusercontent.com/Mickinthemiddle/CLOAK/main/concealment-data.json
```

Default behavior should be conservative:

- prefer a local checked-in or downloaded copy when present
- allow explicit remote fetch

## Versioning

Introduce a `CLOAK_VERSION` file.

Recommended format:

```text
2026-06
2026-06-01
```

Line 1:

- human-facing framework version label

Line 2:

- publication date used as the `modified` timestamp for generated framework objects

If upstream later publishes explicit releases or dataset tags, this file should track those values.

## Navigator Compatibility

The STIX export must satisfy the ATT&CK Navigator expectations described in dogesec’s post [Using the ATT&CK Navigator with non-ATT&CK frameworks](https://www.dogesec.com/blog/build_custom_attck_navigator_layer/).

For the Navigator-compatible matrix bundle, the exporter must ensure:

1. exactly one `x-mitre-matrix` object exists for the framework view
2. the matrix includes `tactic_refs` in the exact left-to-right order desired in the Navigator
3. every tactic is an `x-mitre-tactic`
4. every tactic includes a machine-friendly `x_mitre_shortname`
5. every technique and sub-technique is an `attack-pattern`
6. every technique and sub-technique includes a CLOAK external reference with a stable external ID
7. every technique and sub-technique includes `kill_chain_phases` where `phase_name` equals the parent tactic `x_mitre_shortname`
8. every sub-technique sets `x_mitre_is_subtechnique = true`
9. every sub-technique has a `subtechnique-of` relationship to its parent technique
10. external references use resolvable CLOAK URLs where a stable public route exists

Recommended validation workflow:

1. generate the bundle
2. import it into ATT&CK Navigator using `Create New Layer > More Options > STIX bundle`
3. verify tactic ordering, technique placement, and sub-technique nesting

## STIX Modeling

## Core Mapping

Recommended object mapping for the Navigator-safe export:

| CLOAK element | STIX 2.1 object | Notes |
|---|---|---|
| Framework matrix | `x-mitre-matrix` | required for Navigator |
| Tactic | `x-mitre-tactic` | required for Navigator |
| Technique | `attack-pattern` | required for Navigator |
| Sub-technique | `attack-pattern` | required for Navigator |
| Sub-technique -> technique | `relationship` with `subtechnique-of` | required for Navigator nesting |
| Procedure / software entry | `tool` | ATT&CK-like software modeling |
| Tool -> technique/sub-technique | `relationship` with `uses` | ATT&CK-like procedure/software linkage |
| Framework collection | `x-mitre-collection` | packaging and discovery |
| Support metadata | `identity`, `marking-definition` | producer and markings |

## CLOAK URL Mapping

Where a stable public CLOAK page exists, generated objects should link to `https://opsectechniques.com`.

Observed public route patterns from the current CLOAK site:

- matrix: `https://opsectechniques.com/#matrix`
- tactic: `https://opsectechniques.com/#tactic/<tactic_id>`
- technique: `https://opsectechniques.com/#technique/ta<tactic_id>-te<technique_id>`
- sub-technique: `https://opsectechniques.com/#technique/ta<tactic_id>-te<technique_id>-st<subtechnique_id>`

Examples:

- tactic `7`: `https://opsectechniques.com/#tactic/7`
- technique `62` under tactic `7`: `https://opsectechniques.com/#technique/ta7-te62`
- sub-technique `39` under technique `62` and tactic `7`: `https://opsectechniques.com/#technique/ta7-te62-st39`

Procedure pages do not currently appear to have their own dedicated routes. For procedures, the exporter should link to the nearest stable parent page:

- procedure under technique: the parent technique URL
- procedure under sub-technique: the parent sub-technique URL
- tactic-level procedure, if exported later: the parent tactic URL

If the CLOAK site later adds dedicated procedure routes, the exporter should switch to those canonical URLs.

## Representing CLOAK Category

The CLOAK dataset uses category values such as `Technical`, `Behavioral`, and `Physical`.

STIX already reserves the top-level `type` field for the STIX object type, for example `attack-pattern` or `x-mitre-tactic`. Because of that, the exporter must not replace the STIX `type` field with the CLOAK category.

Recommended representation for CLOAK category on applicable objects:

- `x_cloak_type`: the canonical CLOAK category value
- `labels`: include a normalized category label where the STIX object type supports labels

Examples:

- `x_cloak_type = "Technical"`
- `labels = ["technical"]`

Applicability:

- tactics: only if the source record carries a meaningful category value
- techniques: yes
- sub-techniques: yes
- tools: yes

If the source category is empty, omit both `x_cloak_type` and category `labels`.

## Procedure Modeling Decision

Procedures are the main modeling ambiguity in CLOAK.

Examples in the dataset include:

- software or tools
- operational setups
- behavioral rules
- service choices
- named products

Because that content is mixed, procedures should not be forced into a Navigator-visible ATT&CK technique slot. The primary export should instead model them as ATT&CK-like software or operational support objects.

### Recommended v1 decision

Model procedures as STIX `tool` objects.

Why:

- it keeps the Navigator matrix focused on tactics, techniques, and sub-techniques
- it is much closer to how ATT&CK separates software from techniques
- it avoids procedures appearing as techniques in matrix-oriented consumers
- it gives downstream users a standard STIX type instead of a custom one

Recommended properties:

- `name`
- `description`
- `x_cloak_type`
- `x_cloak_parent_ref`
- `external_references`
- `labels`
- `tool_types`
- `x_mitre_aliases` when aliases are available

Recommended parent relationship:

- `relationship_type = "uses"` from tool to its parent technique or sub-technique

### Caveat

Some CLOAK procedures are likely to be software or services, while others may be closer to operational advice or named setups. If a record is clearly not software-like, the implementation may later need either:

- a secondary custom object model for non-software procedures, or
- a rule-based split between `tool` objects and a secondary export profile

Version 1 can still start with `tool` for all procedures if the main priority is ATT&CK similarity.

### Optional future export

If a downstream consumer later needs procedures as first-class generic STIX behavior objects, the project may add a second export profile. That profile should be separate from the Navigator-safe bundle so procedure records do not affect matrix rendering.

## ATT&CK Alignment

To keep CLOAK structurally close to MITRE ATT&CK, the exporter should follow these conventions where they fit the source data:

1. techniques and sub-techniques use `attack-pattern`
2. software/procedure records use `tool`
3. software-to-technique links use `uses`
4. sub-techniques use `subtechnique-of`
5. matrix navigation is driven by `x-mitre-matrix`, `x-mitre-tactic`, `tactic_refs`, and `kill_chain_phases`
6. ATT&CK-style custom properties should be preferred where they improve interoperability, such as:
   - `x_mitre_version`
   - `x_mitre_modified_by_ref`
   - `x_mitre_domains` if CLOAK later defines meaningful domains
   - `x_mitre_platforms` only if a controlled vocabulary is defined
   - `revoked`
   - `x_mitre_deprecated`
7. support a minimal Navigator bundle and a richer full bundle

Recommended bundle split:

- Navigator bundle:
  - matrix
  - tactics
  - techniques
  - sub-techniques
  - `subtechnique-of` relationships
  - support objects
- Full bundle:
  - everything in the Navigator bundle
  - tools
  - `uses` relationships
  - optional future ATT&CK-like metadata expansions

## Object Requirements

### Common fields

Every generated object should include the standard fields applicable to its type, including:

- `type`
- `spec_version = "2.1"`
- `id`
- `created`
- `modified`
- `created_by_ref`
- `object_marking_refs`
- `external_references`

Recommended static support objects:

- one producer `identity`
- one or more `marking-definition` objects

Recommended ATT&CK-like common properties where applicable:

- `x_mitre_version`
- `x_mitre_modified_by_ref`
- `revoked = false`
- `x_mitre_deprecated = false`

### Matrix

Generate one `x-mitre-matrix` object.

Required properties:

- `name`
- `description`
- `tactic_refs`

Rules:

- `tactic_refs` order defines left-to-right display order in the Navigator
- every referenced object must exist and be an `x-mitre-tactic`

Suggested values:

- `name`: `CLOAK`
- `description`: `Concealment Layers for Online Anonymity and Knowledge`

Recommended external reference:

- `https://opsectechniques.com/#matrix`

### Tactic

Each CLOAK tactic should become an `x-mitre-tactic` with:

- `name`
- `description`
- `x_mitre_shortname`
- `x_mitre_rank`
- external reference to CLOAK
- category metadata when present

Recommended shortname rule:

- lowercase
- replace spaces and slashes with hyphens
- collapse repeated hyphens

Recommended external reference shape:

```json
{
  "source_name": "CLOAK",
  "external_id": "TA-003",
  "url": "https://opsectechniques.com/#tactic/3"
}
```

### Technique and sub-technique

Each technique and sub-technique should become an `attack-pattern`.

Recommended custom properties:

- `x_mitre_is_subtechnique`: boolean
- `x_cloak_type`: `Technical`, `Behavioral`, `Physical`, or empty
- `x_cloak_level`: `technique` or `sub-technique`
- `labels`: normalized category label when present
- `x_mitre_version`
- `x_mitre_modified_by_ref`

Required Navigator-facing properties:

- external reference containing the CLOAK external ID
- `kill_chain_phases`
- `x_mitre_is_subtechnique`

Rules:

- for techniques, set `x_mitre_is_subtechnique = false`
- for sub-techniques, set `x_mitre_is_subtechnique = true`
- `kill_chain_phases[].phase_name` must exactly match the parent tactic `x_mitre_shortname`
- `kill_chain_phases[].kill_chain_name` should be `cloak`

### Procedure

Each procedure should become a `tool` object in v1.

Recommended properties:

- `x_cloak_type`
- `x_cloak_parent_ref`
- `x_cloak_level = "procedure"`
- `labels`: normalized category label when present
- `tool_types`
- `x_mitre_aliases` when aliases are available
- `x_mitre_version`
- `x_mitre_modified_by_ref`

Procedures should not be part of the matrix semantics.

### Collection

Generate one `x-mitre-collection` object listing all generated content objects.

This object should:

- include every generated object in `x_mitre_contents`
- use the framework version date for `modified`
- support bundle discovery and packaging

## Example Object Designs

The following examples are illustrative design targets for the exporter. They are intentionally partial and use placeholder values where the final implementation will generate deterministic IDs and timestamps.

### Matrix example

```json
{
  "type": "x-mitre-matrix",
  "spec_version": "2.1",
  "id": "x-mitre-matrix--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "name": "CLOAK",
  "description": "Concealment Layers for Online Anonymity and Knowledge",
  "tactic_refs": [
    "x-mitre-tactic--<UUIDv5>",
    "x-mitre-tactic--<UUIDv5>"
  ],
  "external_references": [
    {
      "source_name": "CLOAK",
      "url": "https://opsectechniques.com/#matrix",
      "external_id": "CLOAK"
    }
  ],
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ]
}
```

### Tactic example

```json
{
  "type": "x-mitre-tactic",
  "spec_version": "2.1",
  "id": "x-mitre-tactic--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "name": "Anonymous browsing",
  "description": "The adversary is trying to browse anonymously.",
  "x_mitre_shortname": "anonymous-browsing",
  "x_mitre_rank": 1,
  "external_references": [
    {
      "source_name": "CLOAK",
      "url": "https://opsectechniques.com/#tactic/3",
      "external_id": "TA-003"
    }
  ],
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ]
}
```

### Technique example

```json
{
  "type": "attack-pattern",
  "spec_version": "2.1",
  "id": "attack-pattern--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "name": "Anonymous internet connection",
  "description": "The adversary is leveraging public Wi-Fi networks to establish an anonymous internet connection.",
  "external_references": [
    {
      "source_name": "CLOAK",
      "url": "https://opsectechniques.com/#technique/ta3-te9",
      "external_id": "TE-009"
    }
  ],
  "kill_chain_phases": [
    {
      "kill_chain_name": "cloak",
      "phase_name": "anonymous-browsing"
    }
  ],
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ],
  "labels": [
    "technical"
  ],
  "x_mitre_is_subtechnique": false,
  "x_cloak_type": "Technical",
  "x_cloak_level": "technique"
}
```

### Sub-technique example

```json
{
  "type": "attack-pattern",
  "spec_version": "2.1",
  "id": "attack-pattern--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "name": "Garlic routing",
  "description": "Garlic routing is a variant of onion routing that encrypts multiple messages together.",
  "external_references": [
    {
      "source_name": "CLOAK",
      "url": "https://opsectechniques.com/#technique/ta3-te9-st347",
      "external_id": "ST-347"
    }
  ],
  "kill_chain_phases": [
    {
      "kill_chain_name": "cloak",
      "phase_name": "anonymous-browsing"
    }
  ],
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ],
  "labels": [
    "technical"
  ],
  "x_mitre_is_subtechnique": true,
  "x_cloak_type": "Technical",
  "x_cloak_level": "sub-technique"
}
```

### Sub-technique relationship example

```json
{
  "type": "relationship",
  "spec_version": "2.1",
  "id": "relationship--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "relationship_type": "subtechnique-of",
  "source_ref": "attack-pattern--<sub-technique UUIDv5>",
  "target_ref": "attack-pattern--<technique UUIDv5>",
  "description": "ST-347 is a sub-technique of TE-009",
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ]
}
```

### Procedure example

```json
{
  "type": "tool",
  "spec_version": "2.1",
  "id": "tool--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "name": "Kali Anonsurf",
  "description": "Kali-anonsurf is parrotSec's anon surf and stealth ported to work with Kali Linux.",
  "tool_types": [
    "unknown"
  ],
  "x_cloak_type": "Technical",
  "x_cloak_level": "procedure",
  "x_cloak_parent_ref": "attack-pattern--<parent UUIDv5>",
  "labels": [
    "technical"
  ],
  "external_references": [
    {
      "source_name": "CLOAK",
      "url": "https://opsectechniques.com/#technique/ta3-te9",
      "external_id": "TTP-726"
    }
  ],
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ]
}
```

### Procedure relationship example

```json
{
  "type": "relationship",
  "spec_version": "2.1",
  "id": "relationship--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "relationship_type": "uses",
  "source_ref": "tool--<UUIDv5>",
  "target_ref": "attack-pattern--<parent UUIDv5>",
  "description": "TTP-726 uses TE-009",
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ]
}
```

### Collection example

```json
{
  "type": "x-mitre-collection",
  "spec_version": "2.1",
  "id": "x-mitre-collection--<UUIDv5>",
  "created_by_ref": "identity--<UUIDv5>",
  "created": "<VERSION DATE>T00:00:00.000Z",
  "modified": "<VERSION DATE>T00:00:00.000Z",
  "name": "CLOAK",
  "description": "CLOAK STIX 2.1 export",
  "x_mitre_contents": [
    {
      "object_ref": "x-mitre-matrix--<UUIDv5>",
      "object_modified": "<VERSION DATE>T00:00:00.000Z"
    },
    {
      "object_ref": "x-mitre-tactic--<UUIDv5>",
      "object_modified": "<VERSION DATE>T00:00:00.000Z"
    },
    {
      "object_ref": "attack-pattern--<UUIDv5>",
      "object_modified": "<VERSION DATE>T00:00:00.000Z"
    }
  ],
  "external_references": [
    {
      "source_name": "CLOAK",
      "url": "https://opsectechniques.com/#matrix",
      "external_id": "CLOAK"
    }
  ],
  "object_marking_refs": [
    "marking-definition--<UUIDv5>"
  ]
}
```

## ID Strategy

Stable deterministic IDs are required.

### Namespace

Use a single UUIDv5 namespace constant in `src/common.py`.

Recommendation:

- define a CLOAK-specific namespace UUID

### Name inputs

Use normalized source identifiers as UUIDv5 names.

Recommended strategy:

- Tactic: `cloak:tactic:<canonical_id>`
- Technique: `cloak:technique:<canonical_id>`
- Sub-technique: `cloak:subtechnique:<canonical_id>`
- Tool: `cloak:tool:<canonical_id>`
- Relationship: `cloak:relationship:<source_id>-><target_id>:<type>`
- Matrix: `cloak:matrix:CLOAK`
- Collection: `cloak:collection:CLOAK`

This prevents collisions between record levels.

## Normalization Rules

A normalization layer should convert raw upstream JSON into explicit internal records before STIX object creation.

### Canonical internal record shape

Each normalized record should include:

- `source_id`
- `external_id`
- `name`
- `description`
- `cloak_type`
- `level`
- `parent_external_id`
- `parent_level`
- `tactic_external_id`
- `sort_order`

### ID normalization

The current upstream JSON uses numeric IDs for tactics, techniques, and sub-techniques, while procedures already use `TTP-*` style IDs.

Recommended canonical patterns:

- Tactic: `TA-<zero-padded source id>`
- Technique: `TE-<zero-padded source id>`
- Sub-technique: `ST-<source id>`
- Procedure: preserve `TTP-*` as-is

Examples:

- tactic `3` -> `TA-003`
- technique `9` -> `TE-009`
- sub-technique `347` -> `ST-347`
- procedure `TTP-726` -> `TTP-726`

If upstream later ships explicit canonical IDs in the JSON, those should take precedence.

### Text normalization

- trim surrounding whitespace
- preserve meaningful line breaks in descriptions
- replace empty descriptions with `No description provided by CLOAK source.`
- preserve upstream wording unless the project explicitly chooses corrective normalization

## Relationships

Required relationships for v1:

- sub-technique `subtechnique-of` technique
- tool `uses` parent technique or parent sub-technique

Rules:

- every sub-technique must have exactly one `subtechnique-of` relationship
- every tool must have exactly one parent `uses` relationship
- relationship endpoints must exist in the same bundle

## Output Artifacts

Version 1 should generate:

- per-object JSON files in `stix2_objects/`
- one Navigator-safe STIX bundle
- optionally one full bundle including procedures

Recommended outputs:

- `stix2_objects/<stix-id>.json`
- `stix2_objects/cloak-navigator-bundle.json`
- `stix2_objects/cloak-full-bundle.json`

The script should delete and fully regenerate the output directory on each run.

## CLI Behavior

Recommended initial CLI:

```shell
python3 cloak2stix.py
python3 cloak2stix.py --input /path/to/concealment-data.json
python3 cloak2stix.py --output stix2_objects
python3 cloak2stix.py --bundle-name cloak-navigator-bundle.json
python3 cloak2stix.py --no-clean
```

Minimum required behavior:

- fail fast on invalid JSON
- fail fast when required top-level keys are missing
- print generated object counts by type
- exit non-zero on conversion errors

## Validation

The project should validate both source and output.

### Source validation

Check for:

- top-level `tactics` array
- required keys per record type
- duplicate canonical external IDs
- orphan procedures or sub-techniques
- empty names

### STIX validation

Check for:

- valid STIX 2.1 JSON
- unique IDs
- valid relationship endpoints
- collection contents consistency
- matrix `tactic_refs` consistency
- exact match between `kill_chain_phases[].phase_name` and tactic `x_mitre_shortname`
- tool `uses` relationship endpoint consistency

### Navigator validation

Check for:

- tactics render in the expected order
- techniques appear under the expected tactic column
- sub-techniques appear nested beneath the correct parent technique
- tools do not appear as techniques in the Navigator-safe bundle

## Recommended Implementation Phases

### Phase 1

Scaffold the converter:

- create project structure
- add dependencies
- add `CLOAK_VERSION`
- add raw source loader
- add JSON normalizer

### Phase 2

Implement Navigator-safe STIX generation:

- identity
- marking definition
- tactics
- techniques
- sub-techniques
- matrix
- collection
- bundle

### Phase 3

Implement procedures and non-matrix relationships:

- `tool` export
- tool `uses` parent relationships
- full bundle generation
- summary reporting

### Phase 4

Add tests and fixtures:

- minimal fixture dataset
- normalization tests
- deterministic ID tests
- object count tests
- Navigator compatibility tests

## Test Cases

Minimum test coverage should include:

1. Full dataset converts without exception.
2. Same input generates identical IDs across two runs.
3. Every tactic appears in the matrix.
4. Matrix `tactic_refs` order matches the expected CLOAK tactic order.
5. Every technique and sub-technique has the expected `kill_chain_phases` mapping.
6. Every sub-technique has a `subtechnique-of` relationship.
7. Every tool is connected to exactly one parent with `uses`.
8. Tools are absent from the Navigator-safe matrix semantics.
9. No duplicate external IDs are emitted.
10. Bundle object count matches per-object files.

## Open Questions

These should be resolved before implementation is locked:

1. Should the project emit both a Navigator-safe bundle and a full bundle by default?
2. Should CLOAK `type` values also be emitted as STIX `labels`, or only as custom properties?
3. Should future versions offer multiple matrices, such as Technical, Behavioral, and Physical views?
4. Should support objects be vendored locally or generated in this repo?
5. Should remote fetching be enabled by default, or only via an explicit flag?

## Recommended v1 Decisions

To keep implementation moving, v1 should assume:

1. one matrix covering all CLOAK tactics
2. procedures use the STIX `tool` type
3. CLOAK category is stored in custom properties and optionally `labels`
4. local `CLOAK_VERSION` controls `modified`
5. deterministic UUIDv5 IDs with a CLOAK-specific namespace
6. full regeneration of `stix2_objects/` on every run
7. Navigator-safe output is the primary supported export

## Acceptance Criteria

The project should be considered v1-ready when:

1. Running `python3 cloak2stix.py --input concealment-data.json` produces a valid STIX 2.1 Navigator-safe bundle.
2. The bundle contains support objects, matrix, tactics, techniques, sub-techniques, and required relationships.
3. Every generated object includes provenance back to CLOAK.
4. IDs are stable across runs.
5. The bundle imports into ATT&CK Navigator and renders the CLOAK matrix correctly.
