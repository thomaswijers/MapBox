"""Groups: named, ordered lists of maps, for playing through a session."""
import time
import uuid

from config import GROUPS_FILE
from storage import lock, read_json, write_json


def all_groups():
    """Every group as {id, name, maps: [map ids in order]}, oldest first."""
    groups = [{**g, "id": group_id} for group_id, g in read_json(GROUPS_FILE, {}).items()]
    return sorted(groups, key=lambda g: g["added"])


def save(group_id, name, map_ids):
    """Creates a group (group_id None) or replaces its name and maps. Returns its id."""
    with lock:
        groups = read_json(GROUPS_FILE, {})
        if group_id is None:
            group_id = uuid.uuid4().hex
            groups[group_id] = {"added": time.time()}
        elif group_id not in groups:
            raise KeyError(group_id)
        groups[group_id].update(name=name, maps=list(dict.fromkeys(map_ids)))  # no repeats
        write_json(GROUPS_FILE, groups)
    return group_id


def delete(group_id):
    with lock:
        groups = read_json(GROUPS_FILE, {})
        if groups.pop(group_id, None) is not None:
            write_json(GROUPS_FILE, groups)


def remove_map(map_id):
    """Takes a deleted map out of every group."""
    with lock:
        groups = read_json(GROUPS_FILE, {})
        for g in groups.values():
            if map_id in g["maps"]:
                g["maps"].remove(map_id)
        write_json(GROUPS_FILE, groups)
