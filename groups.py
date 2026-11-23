"""Sessions: named, ordered lists of maps, played with Previous and Next.
In the code and files they're called groups, so older data and backups still work."""
from config import GROUPS_FILE
from storage import Collection

_groups = Collection(GROUPS_FILE)

all_groups = _groups.all     # every group as {id, name, maps: [map ids in order]}
delete = _groups.delete


def save(group_id, name, map_ids):
    """Creates a group (group_id None) or replaces its name and maps. Returns its id."""
    return _groups.save(group_id, name=name, maps=list(dict.fromkeys(map_ids)))  # no repeats


def remove_map(map_id):
    """Takes a deleted map out of every group."""
    _groups.change_each(lambda g: g["maps"].remove(map_id) if map_id in g["maps"] else None)
