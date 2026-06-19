from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
import logging
from git import Repo

logger = logging.getLogger(__name__)


def make_hash_from_dict(dct: dict):
    canonical = json.dumps(
        dct, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def crawl_object(object, parent_key=None, parent_id="") -> list[tuple[str, str]]:
    retval = []
    if isinstance(object, dict) and "id" in object:
        hash_dict = {}
        for k in ["id", "type", "name", "description"]:
            if k in object:
                hash_dict[k] = object[k]
        parent_id = make_id(object["id"], parent_key, parent_id)
        object.update(true_id=parent_id, parent_key=parent_key)
        retval.append((object["true_id"], make_hash_from_dict(hash_dict)))
    if isinstance(object, dict):

        for k, v in object.items():
            retval.extend(crawl_object(v, parent_key=k, parent_id=parent_id))
    elif isinstance(object, list):
        for v in object:
            retval.extend(crawl_object(v, parent_key=parent_key, parent_id=parent_id))
        return retval
    else:
        return retval
    return retval


@dataclass
class Entry:
    id: str
    last_hash: str
    created: datetime
    modified: datetime
    commit_ids: list[str]


def read_commits(repo: Repo, file_path="concealment-data.json"):
    """
    Get all objects from the file along with their first seen and last seen commit times.

    Args:
        repo: Git repository object
        file_path: Path to the file within the repository

    Returns:
        dict: Mapping of line_content -> (commit_hash, commit_date)
    """
    if isinstance(repo, str):
        repo = Repo(repo)
    logger.info(f"Analyzing git history for {file_path}...")

    commits = list(repo.iter_commits(paths=file_path))
    commits.reverse()  # Process from oldest to newest

    seen_objects = {}
    last_commit_id = None
    last_commit_time = None
    first_commit_time = datetime.fromtimestamp(commits[0].committed_date, UTC)

    prev_ids = set()

    for idx, commit in enumerate(commits, 1):
        logger.info(
            f"Processing commit {commit.hexsha} ({idx} of {len(commits)} commits)..."
        )

        blob = commit.tree / file_path
        content = blob.data_stream.read().decode("utf-8", errors="ignore")
        full_data = json.loads(content)
        last_commit_time = datetime.fromtimestamp(commit.committed_date, UTC)
        change_count = 0
        new_additions = 0
        total = 0
        current_ids = set()
        for id, hash in crawl_object(full_data):
            total += 1
            entry: Entry = seen_objects.setdefault(
                id,
                Entry(
                    id=id,
                    last_hash="",
                    created=last_commit_time,
                    modified=last_commit_time,
                    commit_ids=[],
                ),
            )
            if entry.last_hash != hash:
                if entry.last_hash == "":
                    new_additions += 1
                else:
                    change_count += 1
                entry.modified = last_commit_time
                entry.last_hash = hash
            entry.commit_ids.append(commit.hexsha[:8])
            current_ids.add(id)

        last_commit_id = commit.hexsha
        removed = len(prev_ids) - len(current_ids.intersection(prev_ids))
        logger.info(
            f"Processed commit {commit.hexsha} (found %d new, %d changes, %d removed, %d total).",
            new_additions,
            change_count,
            removed,
            total,
        )
        prev_ids = current_ids

    return seen_objects, full_data, last_commit_id, first_commit_time, last_commit_time


def make_id(id, type, parent_id):
    if isinstance(id, str):
        return id

    MAPPING = {
        "techniques": "te",
        "tactics": "ta",
        "procedures": "p",
        "subtechniques": "st",
    }
    return f"{parent_id}-{MAPPING[type]}{id}".strip("-")
