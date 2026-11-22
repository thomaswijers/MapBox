"""Saved notes: notes the DM wrote earlier, to put on the screen with one tap."""
import time
import uuid

from config import NOTES_FILE
from overlays import side_of
from storage import lock, read_json, write_json


def all_notes():
    """Every saved note as {id, title, text, side}, oldest first."""
    saved = [{**n, "id": note_id, "side": side_of(n)} for note_id, n in read_json(NOTES_FILE, {}).items()]
    return sorted(saved, key=lambda n: n["added"])


def save(note_id, note):
    """Creates a note (note_id None) or replaces one. `note` comes from overlays.clean.
    Returns its id."""
    with lock:
        saved = read_json(NOTES_FILE, {})
        if note_id is None:
            note_id = uuid.uuid4().hex
            saved[note_id] = {"added": time.time()}
        elif note_id not in saved:
            raise KeyError(note_id)
        saved[note_id].update(title=note["title"], text=note["text"], side=note["side"])
        saved[note_id].pop("corner", None)  # from before sides
        write_json(NOTES_FILE, saved)
    return note_id


def delete(note_id):
    with lock:
        saved = read_json(NOTES_FILE, {})
        if saved.pop(note_id, None) is not None:
            write_json(NOTES_FILE, saved)
