"""Reading and writing the app's small JSON files safely."""
import json
import os
import threading
import time
import uuid

# One lock for every JSON file: writes are rare and quick.
lock = threading.Lock()


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):
        return default


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, path)  # a crash never leaves a half-written file


class NotFound(Exception):
    """Something asked for by id doesn't exist (the page shows it as a 404)."""


class Collection:
    """A JSON file of {id: item}, where every item records when it was "added".
    Sessions (sessions.json) and saved notes (notes.json) are both stored this way."""

    def __init__(self, path):
        self.path = path

    def all(self):
        """Every item as a dict with its "id", oldest first."""
        items = [{**item, "id": item_id} for item_id, item in read_json(self.path, {}).items()]
        return sorted(items, key=lambda item: item.get("added", 0))

    def save(self, item_id, **fields):
        """Creates an item (item_id None) or updates one with `fields`. Returns its id."""
        with lock:
            items = read_json(self.path, {})
            if item_id is None:
                item_id = uuid.uuid4().hex
                items[item_id] = {"added": time.time()}
            elif item_id not in items:
                raise NotFound(item_id)
            items[item_id].update(fields)
            write_json(self.path, items)
        return item_id

    def delete(self, item_id):
        with lock:
            items = read_json(self.path, {})
            if items.pop(item_id, None) is not None:
                write_json(self.path, items)

    def change_each(self, change):
        """Calls change(item) on every item and saves them."""
        with lock:
            items = read_json(self.path, {})
            for item in items.values():
                change(item)
            write_json(self.path, items)
