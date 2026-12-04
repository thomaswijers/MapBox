"""The map library: image files in maps/ with their details in maps/library.json."""
import hashlib
import os
import threading
import time
import uuid
from contextlib import contextmanager

import images
from config import LIBRARY_FILE, MAP_DIR, THUMB_DIR
from storage import lock, read_json, write_json

os.makedirs(THUMB_DIR, exist_ok=True)

_thumb_lock = threading.Lock()  # one thumbnail at a time, never the same one twice


@contextmanager
def _changing():
    """Reads the library to change it and saves it afterwards, all under the lock."""
    with lock:
        library = read_json(LIBRARY_FILE, {})
        yield library
        write_json(LIBRARY_FILE, library)


def _remove(path):
    if os.path.isfile(path):
        os.remove(path)


def all_maps():
    return [{**entry, "id": map_id} for map_id, entry in read_json(LIBRARY_FILE, {}).items()]


def get(map_id):
    return read_json(LIBRARY_FILE, {}).get(map_id)


def version(entry):
    """Changes whenever the map's picture does: added to image links, so browsers can
    keep the images and still get a new one after a rotate or crop."""
    return entry["hash"][:12]


def image_path(entry):
    return os.path.join(MAP_DIR, entry["file"])


def _thumb(map_id):
    return os.path.join(THUMB_DIR, map_id + ".jpg")


def thumbnail_path(map_id, entry):
    """The map's small image for the web page, made the first time it's needed."""
    path = _thumb(map_id)
    with _thumb_lock:
        if not os.path.isfile(path):
            images.make_thumbnail(image_path(entry), path)
    return path


def add(data, extension, name, tags, grid, allow_duplicate=False):
    """Saves a new map. Returns (new id, None), or for a duplicate
    (None, {"id": ..., "name": ...}) of the map that's already saved."""
    digest = hashlib.sha256(data).hexdigest()
    with _changing() as library:
        if not allow_duplicate:
            for existing_id, entry in library.items():
                if entry["hash"] == digest:
                    return None, {"id": existing_id, "name": entry["name"]}
        map_id = uuid.uuid4().hex
        filename = map_id + extension
        with open(os.path.join(MAP_DIR, filename), "wb") as out:
            out.write(data)
        library[map_id] = {"name": name, "file": filename, "hash": digest,
                           "added": time.time(), "tags": tags, "grid": grid}
    return map_id, None


def update(map_id, name, tags, grid):
    with _changing() as library:
        entry = library[map_id]
        if name:
            entry["name"] = name
        entry["tags"] = tags
        entry["grid"] = grid


def replace_image(map_id, data, extension):
    """Saves a rotated or cropped version over the map's picture (no copy is kept)."""
    with _changing() as library:
        entry = library[map_id]
        old_path = image_path(entry)
        entry["file"] = map_id + extension
        with open(image_path(entry), "wb") as out:
            out.write(data)
        if old_path != image_path(entry):
            _remove(old_path)  # it was a PNG and is now a JPEG
        entry["hash"] = hashlib.sha256(data).hexdigest()
        entry.pop("effects", None)  # the squares and lines no longer cover the same spots
        entry.pop("drawing", None)
    with _thumb_lock:
        _remove(_thumb(map_id))


def set_extra(map_id, field, value):
    """Saves something drawn on top of a map: "effects" (see effects.py) or
    "drawing" (see drawing.py). An empty value removes it."""
    with _changing() as library:
        if value:
            library[map_id][field] = value
        else:
            library[map_id].pop(field, None)


def delete(map_id):
    with _changing() as library:
        entry = library.pop(map_id, None)
        if entry is not None:
            _remove(image_path(entry))
            with _thumb_lock:
                _remove(_thumb(map_id))


def clean_name(raw):
    return " ".join(str(raw or "").split())[:80]


def clean_tags(raw):
    """Splits 'a, b, A' (or a list) into ['a', 'b']: trimmed, no duplicates, at most 10."""
    parts = raw if isinstance(raw, list) else str(raw).split(",")
    tags, seen = [], set()
    for tag in parts:
        tag = " ".join(str(tag).split())[:30]
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            tags.append(tag)
    return tags[:10]
