from threading import Event

from anki.collection import Collection
from anki.decks import DeckId
from anki.notes import NoteId
from anki.utils import strip_html

SUSPENDED_QUEUE = -1


def _get_note_ids_for_deck(
    collection: Collection,
    deck_id: int,
    include_suspended: bool,
    cancellation_event: Event | None = None,
) -> set[NoteId]:
    """
    Get the note IDs from a deck and its subdecks.

    Args:
        collection (Collection): The collection with the deck.
        deck_id (int): The ID of the selected deck.
        include_suspended (bool): Whether or not to include notes with suspended cards.
        cancellation_event (Event | None): The event that cancels the loop.

    Returns:
        set[NoteId]: The set of note IDs in the selected deck and its subdecks.
    """

    note_ids: set[NoteId] = set()

    for card_id in collection.decks.cids(DeckId(deck_id), children=True):
        # cancellation event is needed so that an ongoing lookup is stopped if a new lookup occurs while the original is still processing
        # (i.e., when new text is highlighted)
        if cancellation_event is not None and cancellation_event.is_set():
            break

        card = collection.get_card(card_id)

        if not include_suspended and int(card.queue) == SUSPENDED_QUEUE:
            continue

        note_ids.add(card.nid)

    return note_ids


def get_deck_fields(collection: Collection, deck_id: int) -> list[str]:
    fields = set()

    # suspended cards should be included here so that their fields are still counted
    for note_id in _get_note_ids_for_deck(collection, deck_id, include_suspended=True):
        fields.update(collection.get_note(note_id).keys())

    return sorted(fields, key=str.casefold)


def get_deck_vocabulary(
    collection: Collection, deck_id: int, field_name: str
) -> list[str]:
    vocabulary = set()

    for note_id in _get_note_ids_for_deck(collection, deck_id, include_suspended=False):
        note = collection.get_note(note_id)
        if field_name not in note:
            continue

        # strip markup from fields
        word = strip_html(note[field_name]).strip()
        if word:
            vocabulary.add(word)

    return sorted(vocabulary, key=str.casefold)


# TODO: create function to get the familiarity scores of all deck vocab
