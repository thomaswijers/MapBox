"""Saved notes: notes the DM wrote earlier, to put on the screen with one tap."""
from config import NOTES_FILE
from overlays import side_of
from storage import Collection

_notes = Collection(NOTES_FILE)

delete = _notes.delete


def all_notes():
    """Every saved note as {id, title, text, side, show_title}, oldest first."""
    return [{"show_title": True, **n, "side": side_of(n)} for n in _notes.all()]


def save(note_id, note):
    """Creates a note (note_id None) or replaces one. `note` comes from overlays.clean.
    Returns its id."""
    return _notes.save(note_id, title=note["title"], text=note["text"], side=note["side"],
                       show_title=note["show_title"])
