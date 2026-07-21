import json
import logging
import os
from pathlib import Path
import uuid

from git import Repo
from stix2 import AttackPattern, Bundle, Relationship, Tool

from cloak2stix.utils import clone_or_update_repo, load_object_from_url

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

NAMESPACE = uuid.UUID("31afb25e-8f2c-58ea-9727-587c2e76c665")
X_MITRE_DOMAINS = ["cloak"]
X_MITRE_VERSION = "0.1"
TACTIC_ORDER = [
    "Anonymous browsing",
    "Anonymous communication",
    "Anonymous cryptocurrency",
    "Anonymous hosting",
    "Anonymous identity",
    "Anonymous transactions",
    "Data obfuscation",
    "Physical security",
    "Plausible deniability",
    "Reduce attack surface",
    "Risk management",
    "Secure behavior",
    "Tamper protection",
]
OBJECT_MARKING_REFS = [
    "marking-definition--94868c89-83c2-464b-929b-a1a8aa3c8487",
    "marking-definition--31afb25e-8f2c-58ea-9727-587c2e76c665",
]
CREATED_BY_REF = "identity--9779a2db-f98c-5f4b-8d08-8ee04e02dbb5"
REPO_URL = "https://github.com/Mickinthemiddle/CLOAK"

from cloak2stix.crawler import Entry, read_commits


def make_tactic(tactic: dict, entries):
    entry = entries[tactic["true_id"]]
    return dict(
        id="x-mitre-tactic--" + str(uuid.uuid5(namespace=NAMESPACE, name=entry.id)),
        type="x-mitre-tactic",
        spec_version="2.1",
        name=tactic["name"],
        description=tactic["description"],
        x_mitre_shortname=tactic["name"].lower().replace(" ", "-"),
        created=entry.created,
        modified=entry.modified,
        external_references=[
            dict(
                source_name="cloak",
                external_id=entry.id,
                url=make_url_from_id(entry.id, "tactic"),
            )
        ],
        object_marking_refs=OBJECT_MARKING_REFS,
        created_by_ref=CREATED_BY_REF,
        x_mitre_version=X_MITRE_VERSION,
        x_mitre_domains=X_MITRE_DOMAINS,
    )

def make_url_from_id(id, type):
    match type:
        case "tactic":
            return f"https://opsectechniques.com/#tactic/{id[2:]}"
        case "subtechnique" | "technique":
            return f"https://opsectechniques.com/#technique/{id}"

def make_procedure(procedure, entry: Entry, technique_obj: AttackPattern):
    external_refs = [
        dict(
            source_name="cloak",
            external_id=entry.id,
        )
    ]
    if procedure["type"]:
        external_refs.append(
            dict(
                source_name="cloak-category",
                external_id=procedure["type"],
            )
        )
    procedure_obj = Tool(
        id="tool--" + str(uuid.uuid5(namespace=NAMESPACE, name=entry.id)),
        name=procedure["name"],
        description=procedure["description"],
        created=entry.created,
        modified=entry.modified,
        external_references=external_refs,
        object_marking_refs=OBJECT_MARKING_REFS,
        created_by_ref=CREATED_BY_REF,
        tool_types=["unknown"],
        custom_properties={
            "x_mitre_version": X_MITRE_VERSION,
            "x_mitre_domains": X_MITRE_DOMAINS,
        },
    )
    rel = make_relationship(
        source_ref=technique_obj.id,
        target_ref=procedure_obj.id,
        relationship_type="uses",
        created=technique_obj.created,
        modified=technique_obj.modified,
        external_references=technique_obj.external_references[:1]
        + procedure_obj.external_references[:1],
        description=f"{technique_obj.name} uses {procedure_obj.name}",
    )
    return procedure_obj, rel


def crawl_techniques(techniques, tactic_obj, entries, parent_technique=None):
    objects = []
    for technique in techniques:
        technique_obj, *other_objects = make_technique(
            technique,
            entries,
            tactic_obj["x_mitre_shortname"],
            parent_technique=parent_technique,
        )
        objects.append(technique_obj)
        objects.extend(other_objects)
        subtech_objects = crawl_techniques(
            technique.get("subtechniques", []),
            tactic_obj,
            entries,
            parent_technique=technique_obj,
        )
        objects.extend(subtech_objects)
    return objects


def make_relationship(
    source_ref,
    target_ref,
    relationship_type,
    created=None,
    modified=None,
    external_references=None,
    description=None,
):
    """Helper function to create a relationship object"""
    relationship_id = str(
        uuid.uuid5(name=f"{source_ref}+{target_ref}", namespace=NAMESPACE)
    )

    relationship = Relationship(
        type="relationship",
        id="relationship--" + relationship_id,
        created_by_ref=CREATED_BY_REF,
        created=created,
        modified=modified or created,
        relationship_type=relationship_type,
        source_ref=source_ref,
        target_ref=target_ref,
        object_marking_refs=OBJECT_MARKING_REFS,
        external_references=external_references,
        description=description,
        custom_properties={"x_mitre_version": X_MITRE_VERSION},
    )
    return relationship


def make_technique(
    technique: dict,
    entries: dict[str, Entry],
    tactic_short_name: str,
    parent_technique: AttackPattern = None,
):
    entry = entries[technique["true_id"]]
    kill_chain_phases = [
        {
            "phase_name": tactic_short_name,
            "kill_chain_name": "cloak",
        }
    ]
    objects = []
    external_refs = [
        dict(
            source_name="cloak",
            external_id=entry.id,
            url=make_url_from_id(entry.id, "technique"),
        )
    ]
    if technique["type"]:
        external_refs.append(
            dict(
                source_name="cloak-category",
                external_id=technique["type"],
            )
        )
    more_custom = {}
    more_custom.update(x_mitre_domains=X_MITRE_DOMAINS)

    technique_obj = AttackPattern(
        id="attack-pattern--" + str(uuid.uuid5(namespace=NAMESPACE, name=entry.id)),
        name=technique["name"],
        description=technique["description"],
        external_references=external_refs,
        object_marking_refs=OBJECT_MARKING_REFS,
        created_by_ref=CREATED_BY_REF,
        kill_chain_phases=kill_chain_phases,
        custom_properties={
            "x_mitre_version": X_MITRE_VERSION,
            "x_mitre_is_subtechnique": bool(parent_technique),
            "x_mitre_platforms": ["CLOAK"],
            **more_custom,
        },
        created=entry.created,
        modified=entry.modified,
    )
    objects.append(technique_obj)
    if parent_technique:
        rel = make_relationship(
            source_ref=technique_obj.id,
            target_ref=parent_technique.id,
            relationship_type="subtechnique-of",
            created=technique_obj.created,
            modified=technique_obj.modified,
            external_references=technique_obj.external_references[:1]
            + parent_technique.external_references[:1],
            description=f"{technique_obj.name} is a subtechnique of {parent_technique.name}",
        )
        objects.append(rel)
    for procedure in technique["procedures"]:
        procedure_obj, rel = make_procedure(
            procedure, entries[procedure["true_id"]], technique_obj
        )
        objects.append(procedure_obj)
        objects.append(rel)
    return objects


def fetch_external_objects():
    urls = [
        "https://raw.github.com/muchdogesec/stix4doge/main/objects/identity/dogesec.json",
        "https://raw.github.com/muchdogesec/stix4doge/main/objects/marking-definition/cloak2stix.json",
    ]
    objects = [load_object_from_url(url) for url in urls]
    for obj in objects:
        obj["x_mitre_version"] = X_MITRE_VERSION
        obj["x_mitre_domains"] = X_MITRE_DOMAINS
    return objects


def crawl_tactics(full_data: dict, entries):
    objects = []
    tactic_refs_by_name = {}
    for tactic in full_data["tactics"]:
        tactic_obj = make_tactic(tactic, entries)
        objects.append(tactic_obj)
        tactic_refs_by_name[tactic_obj["name"]] = tactic_obj["id"]
        more_objects = crawl_techniques(tactic["techniques"], tactic_obj, entries)
        objects.extend(more_objects)
    missing_tactics = [name for name in TACTIC_ORDER if name not in tactic_refs_by_name]
    extra_tactics = [
        name for name in tactic_refs_by_name.keys() if name not in set(TACTIC_ORDER)
    ]
    if missing_tactics or extra_tactics:
        raise ValueError(
            "Tactic order mismatch. "
            f"Missing tactics: {missing_tactics}. "
            f"Unexpected tactics: {extra_tactics}."
        )
    tactic_refs = [tactic_refs_by_name[name] for name in TACTIC_ORDER]
    logger.info("created %d objects", len(objects))
    return tactic_refs, objects


def make_matrix(tactic_refs, created_time, modified_time):
    matrix_id = "x-mitre-matrix--" + str(uuid.uuid5(NAMESPACE, "CLOAK-matrix"))
    return dict(
        id=matrix_id,
        type="x-mitre-matrix",
        spec_version="2.1",
        name="CLOAK",
        description="Concealment Layers for Online Anonymity and Knowledge",
        created=created_time,
        modified=modified_time,
        created_by_ref=CREATED_BY_REF,
        object_marking_refs=OBJECT_MARKING_REFS,
        tactic_refs=tactic_refs,
        external_references=[
            dict(
                source_name="cloak",
                external_id="CLOAK",
                url="https://opsectechniques.com/#matrix",
            )
        ],
        x_mitre_version=X_MITRE_VERSION,
        x_mitre_domains=X_MITRE_DOMAINS,
    )


def save_as_bundle(save_dir, external_objects, objects, version, commit_id):
    data = external_objects + objects
    bundle_id = "bundle--" + str(uuid.uuid5(NAMESPACE, commit_id))
    bundle_of_all_objects = Bundle(id=bundle_id, objects=data, allow_custom=True)

    # Create folder to store data
    os.makedirs(save_dir, exist_ok=True)

    stix_bundle_file = f"{save_dir}/cloak-bundle-v{version}.json"

    logger.info("writing output to: %s", str(stix_bundle_file))
    with open(stix_bundle_file, "w") as f:
        f.write(json.dumps(json.loads(bundle_of_all_objects.serialize()), indent=4))
    return stix_bundle_file


def main():
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)
    repo = clone_or_update_repo(output_dir / "cloak", REPO_URL)
    entries, full_data, last_commit_id, first_commit_time, last_commit_time = (
        read_commits(repo)
    )
    global X_MITRE_VERSION
    X_MITRE_VERSION = f"{last_commit_time:%y.%m.%d}"
    external_objects = fetch_external_objects()
    tactic_refs, objects = crawl_tactics(full_data, entries)
    matrix = make_matrix(tactic_refs, first_commit_time, last_commit_time)
    save_as_bundle(
        output_dir / "bundle",
        external_objects,
        [matrix] + objects,
        f"{last_commit_time:%y_%m_%d}",
        last_commit_id,
    )
