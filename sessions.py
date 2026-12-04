"""Sessions: named, ordered lists of maps, played with Previous and Next."""
from config import SESSIONS_FILE
from storage import Collection

_sessions = Collection(SESSIONS_FILE)

all_sessions = _sessions.all  # every session as {id, name, maps: [map ids in order]}
delete = _sessions.delete


def save(session_id, name, map_ids):
    """Creates a session (session_id None) or replaces its name and maps. Returns its id."""
    return _sessions.save(session_id, name=name, maps=list(dict.fromkeys(map_ids)))  # no repeats


def remove_map(map_id):
    """Takes a deleted map out of every session."""
    _sessions.change_each(lambda s: s["maps"].remove(map_id) if map_id in s["maps"] else None)
