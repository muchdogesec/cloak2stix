# cloak2stix

This document describes the exporter as it exists in this repository today. It is the canonical documentation for the current implementation.

`cloak2stix` clones the upstream [CLOAK](https://github.com/Mickinthemiddle/CLOAK) repository, walks the git history of `concealment-data.json`, and emits a single STIX 2.1 bundle.

## Scope

The current implementation is a fixed-path exporter:

- one upstream source repository
- one input file: `concealment-data.json`
- one runtime entrypoint: `run_cloak2stix.py`
- one output bundle written under `outputs/bundle/`

There is no CLI parser, no flags, and no alternate export profile.

## Setup

```shell
git clone https://github.com/muchdogesec/cloak2stix
cd cloak2stix
python3 -m venv cloak2stix-venv
source cloak2stix-venv/bin/activate
pip3 install -r requirements.txt
```

## Run

```shell
python run_cloak2stix.py
```

`run_cloak2stix.py` only imports `main()` from `cloak2stix.main` and executes it.

## Runtime Flow

When `main()` runs, it performs this sequence:

1. Create `outputs/` in the current working directory.
2. Download two fixed support objects from raw GitHub URLs.
3. Clone or update the upstream CLOAK repository into `outputs/cloak`.
4. Read every commit that touched `concealment-data.json`, oldest to newest.
5. Traverse the JSON objects found in each historical revision.
6. Track when each source object first appeared and when its content last changed.
7. Build STIX objects for tactics, techniques, sub-techniques, tools, and relationships.
8. Build one matrix object containing all tactic refs.
9. Write one STIX bundle to `outputs/bundle/cloak-bundle-v<yy.mm.dd>.json`.

The filename version suffix comes from the date of the last processed CLOAK commit.

## Inputs

### Upstream repository

The source repository is hard-coded:

- `https://github.com/Mickinthemiddle/CLOAK`

If `outputs/cloak` already exists, `clone_or_update_repo()` opens it and runs `origin.pull()`. Otherwise it clones the repository into that path.

### Support objects

`fetch_external_objects()` downloads these fixed objects:

- `https://raw.github.com/muchdogesec/stix4doge/main/objects/identity/dogesec.json`
- `https://raw.github.com/muchdogesec/stix4doge/main/objects/marking-definition/cloak2stix.json`

These are included in the final bundle ahead of generated CLOAK content.

## History And Provenance

`read_commits()` is the core history loader. It iterates over every commit affecting `concealment-data.json` and parses the file content at each revision.

Each discovered source object is tracked in an `Entry` containing:

- `id`
- `last_hash`
- `created`
- `modified`
- `commit_ids`

`created` is the timestamp of the first commit where the object appears. `modified` is updated whenever the tracked object hash changes. `commit_ids` stores the short hashes of every commit in which the object appears.

### Object traversal

`crawl_object()` recursively walks dictionaries and lists. For each dictionary that contains an `id`, it:

- extracts `id`, `type`, `name`, and `description` for hashing
- computes a canonical SHA-256 hash from those fields
- adds `true_id`
- adds `parent_key`

The traversal mutates the parsed CLOAK JSON in place.

### ID normalization

If a source `id` is already a string, it is left unchanged.

If a source `id` is numeric, `make_id()` expands it using the parent collection name:

- `tactics` -> `ta`
- `techniques` -> `te`
- `subtechniques` -> `st`
- `procedures` -> `p`

IDs are hierarchical, so nested objects inherit the parent path. For example, a sub-technique ID becomes a string like `ta7-te62-st39`.

### STIX ID generation

Generated STIX object IDs are deterministic UUIDv5 values using the fixed namespace:

- `31afb25e-8f2c-58ea-9727-587c2e76c665`

The exporter combines a STIX type prefix with `uuid.uuid5()` over a stable source value:

- tactics: `x-mitre-tactic--` + UUIDv5 of the tactic `Entry.id`
- techniques: `attack-pattern--` + UUIDv5 of the technique `Entry.id`
- sub-techniques: `attack-pattern--` + UUIDv5 of the sub-technique `Entry.id`
- tools: `tool--` + UUIDv5 of the procedure `Entry.id`
- matrix: `x-mitre-matrix--` + UUIDv5 of the fixed string `CLOAK-matrix`
- relationships: `relationship--` + UUIDv5 of the string `<source_ref>+<target_ref>`
- bundle: `bundle--` + UUIDv5 of the last processed git commit hash

Examples of the stable source values used as UUIDv5 names:

- tactic: `ta3`
- technique: `ta3-te9`
- sub-technique: `ta3-te9-st374`
- tool: `TTP-724`

Because the namespace and input names are fixed, the same CLOAK source object always generates the same STIX ID across runs.

## STIX Modelling

The exporter emits one bundle containing support objects plus generated CLOAK content.

### Common generated fields

Generated objects use these shared values:

- `spec_version = "2.1"`
- `created_by_ref = "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5"`
- `x_mitre_version = "0.1"`
- `object_marking_refs`
  - `marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487`
  - `marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665`
- `x_mitre_domains = ["cloak"]`

The fetched support objects are also stamped with:

- `x_mitre_version = "0.1"`
- `x_mitre_domains = ["cloak"]`

Generated IDs are deterministic UUIDv5 values using the namespace `31afb25e-8f2c-58ea-9727-587c2e76c665`.

### Tactics

Each CLOAK tactic is emitted as a custom `x-mitre-tactic` object.

Properties set by `make_tactic()`:

- deterministic `x-mitre-tactic--<uuid>`
- `name`
- `description`
- `x_mitre_shortname`
- `created`
- `modified`
- one CLOAK external reference
- shared markings and `created_by_ref`
- `x_mitre_domains = ["cloak"]`

`x_mitre_shortname` is currently generated by lowercasing the tactic name and replacing spaces with hyphens.

Tactic URLs are generated as:

- `https://opsectechniques.com/#tactic/<numeric-id>`

### Techniques And Sub-techniques

Each technique and sub-technique is emitted as an `attack-pattern`.

Properties set by `make_technique()`:

- deterministic `attack-pattern--<uuid>`
- `name`
- `description`
- `created`
- `modified`
- one CLOAK external reference
- an optional `cloak-category` external reference when the source object has a `type`
- one `kill_chain_phases` entry
- `x_mitre_platforms = ["CLOAK"]`
- `x_mitre_is_subtechnique`
- `x_mitre_domains = ["cloak"]`

`kill_chain_phases` is always:

- `kill_chain_name = "cloak"`
- `phase_name = <parent tactic shortname>`

Techniques and sub-techniques currently use the same URL shape:

- `https://opsectechniques.com/#technique/<normalized-id>`

If a technique is nested under another technique, the exporter also creates a `subtechnique-of` relationship from child to parent.
Each technique and sub-technique external reference is generated from that object's own normalized CLOAK ID, so the `external_id` and `url` are unique to the relevant object.

### Procedures

Procedures are currently emitted as standard STIX `tool` objects.

Properties set by `make_procedure()`:

- deterministic `tool--<uuid>`
- `name`
- `description`
- `created`
- `modified`
- one CLOAK external reference containing the procedure `external_id`
- an optional `cloak-category` external reference when the source procedure has a `type`
- `tool_types = ["unknown"]`
- `x_mitre_domains = ["cloak"]`
- shared markings and `created_by_ref`

Tool external references do not currently include a URL. They only preserve the procedure's own CLOAK `external_id`.

### Relationships

Relationships are emitted as standard STIX `relationship` objects with deterministic UUIDv5 IDs derived from `source_ref` and `target_ref`.

The current exporter creates:

- `subtechnique-of`
- `uses`

`uses` relationships point from the parent technique or sub-technique to the generated tool object.

### Matrix

The exporter emits one `x-mitre-matrix` object via `make_matrix()`.

Properties:

- deterministic `x-mitre-matrix--<uuid>`
- `name = "CLOAK"`
- `description = "Concealment Layers for Online Anonymity and Knowledge"`
- `tactic_refs` in the explicit CLOAK site order
- `created`
- `modified`
- one CLOAK external reference to `https://opsectechniques.com/#matrix`
- shared markings, `created_by_ref`, and `x_mitre_domains`

The matrix `created` timestamp comes from the first commit touching `concealment-data.json`. The matrix `modified` timestamp comes from the last such commit.
The current enforced tactic order is:

1. `Anonymous browsing`
2. `Anonymous communication`
3. `Anonymous cryptocurrency`
4. `Anonymous hosting`
5. `Anonymous identity`
6. `Anonymous transactions`
7. `Data obfuscation`
8. `Physical security`
9. `Plausible deniability`
10. `Reduce attack surface`
11. `Risk management`
12. `Secure behavior`
13. `Tamper protection`

## JSON STIX Modelling

### Matrix example

```json
{
  "type": "x-mitre-matrix",
  "spec_version": "2.1",
  "id": "x-mitre-matrix--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<FIRST_COMMIT_TIMESTAMP>",
  "modified": "<LAST_COMMIT_TIMESTAMP>",
  "name": "CLOAK",
  "description": "Concealment Layers for Online Anonymity and Knowledge",
  "tactic_refs": [
    "x-mitre-tactic--<UUIDv5>",
    "x-mitre-tactic--<UUIDv5>"
  ],
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "CLOAK",
      "url": "https://opsectechniques.com/#matrix"
    }
  ],
  "x_mitre_version": "0.1",
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "x_mitre_domains": [
    "cloak"
  ]
}
```

### Tactic example

```json
{
  "type": "x-mitre-tactic",
  "spec_version": "2.1",
  "id": "x-mitre-tactic--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<ENTRY_CREATED_TIMESTAMP>",
  "modified": "<ENTRY_MODIFIED_TIMESTAMP>",
  "name": "<TACTIC_NAME>",
  "description": "<TACTIC_DESCRIPTION>",
  "x_mitre_shortname": "<lowercase-name-with-hyphens>",
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "ta7",
      "url": "https://opsectechniques.com/#tactic/<ID>"
    }
  ],
  "x_mitre_version": "0.1",
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "x_mitre_domains": [
    "cloak"
  ]
}
```

### Technique example

```json
{
  "type": "attack-pattern",
  "spec_version": "2.1",
  "id": "attack-pattern--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<ENTRY_CREATED_TIMESTAMP>",
  "modified": "<ENTRY_MODIFIED_TIMESTAMP>",
  "name": "<TECHNIQUE_NAME>",
  "description": "<TECHNIQUE_DESCRIPTION>",
  "kill_chain_phases": [
    {
      "kill_chain_name": "cloak",
      "phase_name": "<TACTIC_SHORTNAME>"
    }
  ],
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "<TECHNIQUE_ID>",
      "url": "https://opsectechniques.com/#technique/<TECHNIQUE_ID>"
    },
    {
      "source_name": "cloak-category",
      "external_id": "<SOURCE_TYPE>"
    }
  ],
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "x_mitre_version": "0.1",
  "x_mitre_platforms": [
    "CLOAK"
  ],
  "x_mitre_is_subtechnique": false,
  "x_mitre_domains": [
    "cloak"
  ]
}
```

### Sub-technique example

```json
{
  "type": "attack-pattern",
  "spec_version": "2.1",
  "id": "attack-pattern--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<ENTRY_CREATED_TIMESTAMP>",
  "modified": "<ENTRY_MODIFIED_TIMESTAMP>",
  "name": "<SUBTECHNIQUE_NAME>",
  "description": "<SUBTECHNIQUE_DESCRIPTION>",
  "kill_chain_phases": [
    {
      "kill_chain_name": "cloak",
      "phase_name": "<TACTIC_SHORTNAME>"
    }
  ],
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "<SUBTECHNIQUE_ID>",
      "url": "https://opsectechniques.com/#technique/<SUBTECHNIQUE_ID>"
    },
    {
      "source_name": "cloak-category",
      "external_id": "<SOURCE_TYPE>"
    }
  ],
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "x_mitre_version": "0.1",
  "x_mitre_platforms": [
    "CLOAK"
  ],
  "x_mitre_is_subtechnique": true,
  "x_mitre_domains": [
    "cloak"
  ]
}
```

### Tool example

```json
{
  "type": "tool",
  "spec_version": "2.1",
  "id": "tool--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<ENTRY_CREATED_TIMESTAMP>",
  "modified": "<ENTRY_MODIFIED_TIMESTAMP>",
  "name": "<PROCEDURE_NAME>",
  "description": "<PROCEDURE_DESCRIPTION>",
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "<TOOL_ID>"
    },
    {
      "source_name": "cloak-category",
      "external_id": "<SOURCE_TYPE>"
    }
  ],
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "tool_types": [
    "unknown"
  ],
  "x_mitre_version": "0.1",
  "x_mitre_domains": [
    "cloak"
  ]
}
```

### Relationship examples

```json
{
  "type": "relationship",
  "spec_version": "2.1",
  "id": "relationship--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<ENTRY_CREATED_TIMESTAMP>",
  "modified": "<ENTRY_MODIFIED_TIMESTAMP>",
  "relationship_type": "subtechnique-of",
  "source_ref": "attack-pattern--<SUBTECHNIQUE_UUIDv5>",
  "target_ref": "attack-pattern--<TECHNIQUE_UUIDv5>",
  "description": "<SUBTECHNIQUE_NAME> is a subtechnique of <TECHNIQUE_NAME>",
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "x_mitre_version": "0.1",
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "<SUBTECHNIQUE_ID>",
      "url": "https://opsectechniques.com/#technique/<SUBTECHNIQUE_ID>"
    },
    {
      "source_name": "cloak",
      "external_id": "<PARENT_TECHNIQUE_ID>",
      "url": "https://opsectechniques.com/#technique/<PARENT_TECHNIQUE_ID>"
    }
  ]
}
```

```json
{
  "type": "relationship",
  "spec_version": "2.1",
  "id": "relationship--<UUIDv5>",
  "created_by_ref": "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5",
  "created": "<ENTRY_CREATED_TIMESTAMP>",
  "modified": "<ENTRY_MODIFIED_TIMESTAMP>",
  "relationship_type": "uses",
  "source_ref": "attack-pattern--<TECHNIQUE_UUIDv5>",
  "target_ref": "tool--<TOOL_UUIDv5>",
  "description": "<TECHNIQUE_NAME> uses <TOOL_NAME>",
  "object_marking_refs": [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665"
  ],
  "x_mitre_version": "0.1",
  "external_references": [
    {
      "source_name": "cloak",
      "external_id": "<TECHNIQUE_ID>",
      "url": "https://opsectechniques.com/#technique/<TECHNIQUE_ID>"
    },
    {
      "source_name": "cloak",
      "external_id": "<TOOL_ID>"
    }
  ]
}
```

## Bundle Output

`save_as_bundle()` writes a single STIX bundle with `allow_custom=True`.

The bundle ID is a deterministic UUIDv5 derived from the last processed commit hash.

Output path:

- `outputs/bundle/cloak-bundle-v<yy.mm.dd>.json`

## Actual Output Shape

The bundle currently contains:

- two fetched support objects
- one `x-mitre-matrix`
- generated `x-mitre-tactic` objects
- generated `attack-pattern` objects for techniques
- generated `attack-pattern` objects for sub-techniques
- generated `tool` objects
- `subtechnique-of` relationships
- `uses` relationships

## Current Limitations

The implementation does not currently provide:

- a CLI
- configurable input modes
- a collection object
- separate Navigator and full export bundles
- procedure URLs in generated external references
- any additional repository-fetch abstraction beyond `clone_or_update_repo()`
