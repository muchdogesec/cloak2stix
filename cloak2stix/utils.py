from functools import lru_cache
import logging
import os
import json
from pathlib import Path
from git import Repo
import requests
from stix2 import FileSystemStore
from datetime import datetime

# file_system = "stix2_objects"
# if not os.path.exists(file_system):
#     os.makedirs(file_system)
# fs = FileSystemStore("stix2_objects")

@lru_cache
def load_object_from_url(url):
    try:
        response = requests.get(url)
        response.raise_for_status()  # Raise an HTTPError for bad responses
        return json.loads(response.text)
    except requests.exceptions.RequestException as e:
        print(f"Error loading JSON from {url}: {e}")
        raise


def clone_or_update_repo(repo_path, repo_url):
    """Clone the repository or pull latest changes if it already exists"""
    if os.path.exists(repo_path):
        logging.info(
            f"Repository already exists at {repo_path}, pulling latest changes..."
        )
        repo = Repo(repo_path)
        origin = repo.remotes.origin
        origin.pull()
    else:
        logging.info(f"Cloning repository from {repo_url}...")
        repo = Repo.clone_from(repo_url, repo_path)
    logging.info("Repository ready")
    logging.info("HEAD commit id: %s", repo.head.commit.hexsha)
    return repo