# cloak2stix Specification

## Current Status

This document describes the code as it exists today. It does not describe a planned architecture.

The repository currently contains a fixed-path exporter that clones the upstream CLOAK repository, walks `concealment-data.json` through git history, and writes one STIX bundle.

The current exporter imports successfully and builds the bundle path described below.

## Setup

Install the required dependencies using:

```shell
# clone the latest code
git clone https://github.com/muchdogesec/cloak2stix
cd cloak2stix
# create a venv
python3 -m venv cloak2stix-venv
source cloak2stix-venv/bin/activate
# install requirements
pip3 install -r requirements.txt
```

## Entry Point

The runtime entrypoint is `run_cloak2stix.py`.

That file simply imports `main()` from `cloak2stix.main` and calls it.

There is no CLI parser, no subcommands, and no runtime flags.

## Runtime Flow

When `main()` runs, it follows this sequence:

1. Create `outputs/` in the current working directory.
2. Load three fixed support objects from raw GitHub URLs.
3. Clone or update the upstream CLOAK repository into `outputs/cloak`.
4. Read the git history for `concealment-data.json`.
5. Traverse the current CLOAK JSON document and build STIX objects.
6. Build a matrix object containing all tactic refs.
7. Serialize everything into one bundle at `outputs/bundle/cloak-bundle-v<version>.json`.

The version suffix comes from the commit date of the last processed commit, formatted as `yy.mm.dd`.

## Input Handling

### Upstream repository

The source repository is hard-coded:

- `https://github.com/Mickinthemiddle/CLOAK`

`clone_or_update_repo()` behaves as follows:

- if the target path already exists, it opens the existing repo and runs `origin.pull()`
- otherwise it clones the repository into that path
- it logs the resulting HEAD commit hash

### Support objects

`fetch_external_objects()` always downloads the same three JSON objects:

- `https://raw.github.com/muchdogesec/stix4doge/main/objects/identity/dogesec.json`
- `https://raw.github.com/muchdogesec/stix4doge/main/objects/marking-definition/cloak2stix.json`
- `https://raw.github.com/muchdogesec/stix4doge/main/objects/identity/cloak2stix.json`

These objects are prepended to the generated CLOAK content before the bundle is written.
Every fetched and generated object gets `x_mitre_domains = ["CLOAK"]`.

## History Analysis

`read_commits(repo, file_path="concealment-data.json")` is the core data-loading function.

It:

- iterates over every commit that touches `concealment-data.json`
- processes commits from oldest to newest
- loads the JSON from each commit tree
- walks the JSON structure with `crawl_object()`
- tracks when each object first appears and when its hash changes
- records a short commit hash for every commit in which an object appears
- returns the object map, the latest parsed JSON, the last commit hash, and a version string

### Object traversal

`crawl_object(object, parent_key=None)` recursively walks dictionaries and lists.

For each dictionary encountered under a parent key, it:

- computes a canonical SHA-256 hash from `id`, `type`, `name`, and `description`
- adds `true_id`
- adds `parent_key`
- returns a `(true_id, hash)` tuple

The traversal mutates the parsed JSON objects in place.

### ID normalization

`make_id(id, type)` leaves string IDs unchanged.

For numeric IDs it uses fixed prefixes based on the parent collection name:

- `techniques` -> `CL-TE`
- `tactics` -> `CL-TA`
- `procedures` -> `CL-P`
- `subtechniques` -> `CL-ST`

The numeric portion is zero-padded to three digits.

## STIX Construction

### `Entry`

`Entry` stores:

- `id`
- `last_hash`
- `created`
- `modified`
- `commit_ids`

`created` is set when an object is first seen.
`modified` is updated whenever the object content hash changes.

### Tactics

`make_tactic(tactic, entries)` builds a custom `x-mitre-tactic` dictionary.

The function uses:

- the source tactic `name` and `description`
- a deterministic UUIDv5 based on the entry ID
- a CLOAK external reference with the source entry ID
- fixed `created_by_ref` and `object_marking_refs`
- `x_mitre_domains = ["CLOAK"]`

### Techniques

`make_technique(technique, entries, tactic_short_name, parent_technique=None)` builds an `AttackPattern`.

It:

- derives a deterministic `attack-pattern--...` ID from the entry ID
- sets one `kill_chain_phases` entry whose `phase_name` is the tactic shortname
- sets `x_mitre_version = "2.1"`
- sets `x_mitre_is_subtechnique` based on whether `parent_technique` was provided
- adds a CLOAK external reference
- adds a second external reference with `source_name = "technique_type"` when the source technique has a `type`
- creates a `subtechnique-of` relationship when the technique is nested under another technique
- recurses into any procedures attached to the technique

### Procedures

`make_procedure(procedure, entry, technique_obj)` builds a `Procedure` object from `stix2extensions`.

It:

- derives a deterministic `procedure--...` ID from the entry ID
- copies `name`, `description`, `created`, and `modified` from the entry data
- adds a CLOAK external reference
- adds a `procedure_type` external reference when the source procedure has a `type`
- creates a `uses` relationship from the parent technique to the procedure

Procedures are modeled as Procedure extension objects, not as `tool` objects.
They also carry `x_mitre_domains = ["CLOAK"]`.

### Recursion

`crawl_techniques(techniques, tactic_obj, entries, parent_technique=None)`:

- loops through each technique under a tactic
- builds the technique object
- appends any generated relationships or procedure objects
- recurses into nested sub-techniques

The result is a flat list of generated STIX objects.

### Relationships

`make_relationship(...)` creates a standard STIX `Relationship` object.

It:

- derives the relationship ID from the source and target refs using UUIDv5
- uses the shared fixed `created_by_ref`
- copies `created` and `modified` when available
- attaches the shared markings and optional description
- adds `x_mitre_domains = ["CLOAK"]`

The current exporter creates:

- `subtechnique-of`
- `uses`

### Matrix

`make_matrix(tactic_refs, created_time)` builds a custom `x-mitre-matrix` object.

It:

- uses the `CLOAK` matrix name and description
- includes every tactic ref in the order they were discovered
- links to `https://opsectechniques.com/#matrix`
- carries `x_mitre_domains = ["CLOAK"]`

## Bundle Output

`save_as_bundle(save_dir, external_objects, objects, version, commit_id)`:

- concatenates the support objects and generated CLOAK objects
- creates a STIX `Bundle` with `allow_custom=True`
- derives the bundle ID from the last commit hash
- writes pretty-printed JSON to `outputs/bundle/cloak-bundle-v<version>.json`

## Actual Output Shape

The bundle currently contains:

- one matrix object
- three fetched support objects
- generated tactics
- generated techniques
- generated sub-techniques
- generated procedures
- `subtechnique-of` relationships
- `uses` relationships
- `x_mitre_domains = ["CLOAK"]` on fetched and generated objects

The current implementation does not generate:

- a collection object
- a Navigator-specific object split
- a configurable input mode

## Known Gaps

- `fetch_repo()` is defined but unused.
- `REPO_URL` is hard-coded.
- the support-object URLs are hard-coded.
- the exporter depends on network access at runtime.
