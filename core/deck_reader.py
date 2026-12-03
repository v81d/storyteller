import random
import unicodedata
from enum import Enum
from threading import Event

from anki.collection import Collection
from anki.decks import DeckId
from anki.notes import NoteId
from anki.utils import ids2str, strip_html

from .difficulty import (
    CardProgress,
    FamiliarityCategory,
    FamiliarityEstimate,
    estimate_vocabulary_familiarity,
)

SUSPENDED_QUEUE = -1

# for sorting
FAMILIARITY_CATEGORY_ORDER = {
    FamiliarityCategory.UNFAMILIAR: 0,
    FamiliarityCategory.LEARNING: 1,
    FamiliarityCategory.FAMILIAR: 2,
}


class VocabularySortMode(str, Enum):
    RANDOM = "Random"
    RECENCY_DESCENDING = "Most Recent to Least Recent"
    RECENCY_ASCENDING = "Least Recent to Most Recent"
    FAMILIARITY_DESCENDING = "Most Familiar to Least Familiar"
    FAMILIARITY_ASCENDING = "Least Familiar to Most Familiar"
    LENGTH_DESCENDING = "Longest to Shortest"
    LENGTH_ASCENDING = "Shortest to Longest"


def clean_string(value: str) -> str:
    normalized_word = unicodedata.normalize("NFD", value.casefold())
    return "".join(
        char
        for char in normalized_word
        if not unicodedata.category(char).startswith("M")  # skip all marks
    )


def _is_word_character(char: str) -> bool:
    category = unicodedata.category(char)
    return (
        category[0] in ("L", "M", "N") or category == "Pc"
    )  # letters, marks, numbers, or connector punctuation


def _uses_unspaced_script(text: str) -> bool:
    for char in text:
        code_point = ord(char)

        # languages without spaces
        if (
            0x3040 <= code_point <= 0x30FF  # Japanese kana
            or 0x3400 <= code_point <= 0x4DBF  # CJK extension
            or 0x4E00 <= code_point <= 0x9FFF  # Chinese and Japanese Han
            or 0xF900 <= code_point <= 0xFAFF  # CJK compatibility
            or 0x20000 <= code_point <= 0x323AF  # CJK extensions
            or 0x0E00 <= code_point <= 0x0E7F  # Thai
            or 0x0E80 <= code_point <= 0x0EFF  # Lao
            or 0x1780 <= code_point <= 0x17FF  # Khmer
            or 0x1000 <= code_point <= 0x109F  # Myanmar
            or 0x0F00 <= code_point <= 0x0FFF  # Tibetan
        ):
            return True

    return False


def _matches_vocabulary(text: str, word: str) -> bool:
    text = clean_string(text)
    word = clean_string(word)

    if not text or not word:
        return False

    # if the language uses no spaces, just check if the word is in the text
    if _uses_unspaced_script(word):
        return word in text

    # if the language DOES use spaces, we need to use word boundaries
    position = 0

    while True:
        position = text.find(
            word, position
        )  # find first instance of word from position
        if position == -1:  # word not found at all
            return False

        end = position + len(word)  # calculate end of word

        # check if the chars before and after are from another word
        left_bound = position == 0 or not _is_word_character(text[position - 1])
        right_bound = end == len(text) or not _is_word_character(text[end])

        if left_bound and right_bound:
            return True

        position += 1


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


def assess_deck_vocabulary(
    collection: Collection,
    deck_id: int,
    field_name: str,
    vocabulary_sort_mode: VocabularySortMode,
) -> dict[str, FamiliarityEstimate]:
    """
    Get the vocabulary items with familiarity scores from the user's review progress.

    Args:
        collection (Collection): The collection with the selected deck.
        deck_id (int): The ID of the selected deck.
        field_name (str): The name of the field.
        vocabulary_sort_mode (VocabularySortMode): The sorting mode of the vocabulary.

    Returns:
        dict[str, FamiliarityEstimate]: The familiarity of each vocabulary item.
    """

    vocabulary_word_by_note_id: dict[NoteId, str | None] = {}
    card_progress_by_word: dict[str, list[CardProgress]] = {}

    for card_id in collection.decks.cids(DeckId(deck_id), children=True):
        card = collection.get_card(card_id)

        # skip suspended cards
        if int(card.queue) == SUSPENDED_QUEUE:
            continue

        note_id = card.nid
        if note_id not in vocabulary_word_by_note_id:
            # add new unique word to map
            note = collection.get_note(note_id)
            if field_name in note:
                vocabulary_word = strip_html(note[field_name]).strip()
                vocabulary_word_by_note_id[note_id] = vocabulary_word or None
            else:
                vocabulary_word_by_note_id[note_id] = None

        vocabulary_word = vocabulary_word_by_note_id[note_id]
        if not vocabulary_word:
            continue

        # get the progress list for the vocab (or create one) and add a CardProgress instance to it
        card_progress_by_word.setdefault(vocabulary_word, []).append(
            CardProgress(
                review_count=int(card.reps),
                lapse_count=int(card.lapses),
                interval_days=max(float(card.ivl), 0.0),
                queue=int(card.queue),
            )
        )

    def get_last_reviewed_by_word() -> dict[str, int]:
        """
        Get the last reviewed cards by word.

        Returns:
            dict[str, int]: The words and the timestamp at which they were last reviewed.
        """

        deck_ids = [
            DeckId(deck_id),
            *(child_id for _, child_id in collection.decks.children(DeckId(deck_id))),
        ]
        rows = collection.db.all(
            f"""
            SELECT c.nid, MAX(r.id)
            FROM cards AS c
            JOIN revlog AS r ON r.cid = c.id
            WHERE c.did IN {ids2str(deck_ids)}
                AND c.queue != ?
            GROUP BY c.nid
            """,
            SUSPENDED_QUEUE,
        )

        last_reviewed_by_word: dict[str, int] = {}

        for note_id, timestamp in rows:
            word = vocabulary_word_by_note_id.get(NoteId(note_id))
            if word is not None:
                last_reviewed_by_word[word] = max(
                    last_reviewed_by_word.get(word, 0),
                    timestamp,
                )

        return last_reviewed_by_word

    assessments = {
        vocabulary_word: estimate_vocabulary_familiarity(card_progress_records)
        for vocabulary_word, card_progress_records in card_progress_by_word.items()
    }

    match vocabulary_sort_mode:
        case VocabularySortMode.RANDOM:
            items = list(assessments.items())
            random.shuffle(items)
            return dict(
                sorted(
                    items,
                    key=lambda item: FAMILIARITY_CATEGORY_ORDER[
                        item[1].category
                    ],  # still keep familiar and learning at top
                    reverse=True,
                )
            )
        case VocabularySortMode.RECENCY_DESCENDING:
            last_reviewed_by_word = get_last_reviewed_by_word()
            return dict(
                sorted(
                    assessments.items(),
                    key=lambda item: last_reviewed_by_word.get(item[0], 0),
                    reverse=True,
                )
            )
        case VocabularySortMode.RECENCY_ASCENDING:
            last_reviewed_by_word = get_last_reviewed_by_word()
            return dict(
                sorted(
                    assessments.items(),
                    key=lambda item: last_reviewed_by_word.get(item[0], 0),
                )
            )
        case VocabularySortMode.FAMILIARITY_DESCENDING:
            return dict(
                sorted(
                    assessments.items(),
                    key=lambda item: (
                        FAMILIARITY_CATEGORY_ORDER[item[1].category],
                        item[1].score,
                    ),
                    reverse=True,
                )
            )
        case VocabularySortMode.FAMILIARITY_ASCENDING:
            return dict(
                sorted(
                    assessments.items(),
                    key=lambda item: (
                        -FAMILIARITY_CATEGORY_ORDER[item[1].category],
                        item[1].score,
                    ),
                )
            )
        case VocabularySortMode.LENGTH_DESCENDING:
            return dict(
                sorted(
                    assessments.items(),
                    key=lambda item: (
                        FAMILIARITY_CATEGORY_ORDER[item[1].category],
                        len(item[0]),
                    ),
                    reverse=True,
                )
            )
        case VocabularySortMode.LENGTH_ASCENDING:
            return dict(
                sorted(
                    assessments.items(),
                    key=lambda item: (
                        -FAMILIARITY_CATEGORY_ORDER[item[1].category],
                        len(item[0]),
                    ),
                )
            )


def get_deck_dictionary_entries(
    collection: Collection,
    deck_id: int,
    source_field_name: str,
    selected_text: str,
    cancellation_event: Event | None = None,
) -> dict[str, list[dict[str, str]]]:
    """
    Get the other fields from notes matching the selected vocabulary.

    Args:
        collection (Collection): The collection with the selected deck.
        deck_id (int): The ID of the selected deck.
        source_field_name (str): The field containing the vocabulary value.
        selected_text (str): The selected text from the passage.
        cancellation_event (Event | None): The event that cancels the loop.

    Returns:
        dict[str, list[dict[str, str]]]: The field values of each word.
    """

    if not selected_text:
        return {}

    matching_entries: dict[str, list[dict[str, str]]] = {}

    note_ids = _get_note_ids_for_deck(
        collection,
        deck_id,
        include_suspended=False,
        cancellation_event=cancellation_event,
    )

    for note_id in sorted(note_ids):
        if cancellation_event is not None and cancellation_event.is_set():
            return {}

        note = collection.get_note(note_id)
        if source_field_name not in note:
            continue

        vocabulary_value = strip_html(note[source_field_name]).strip()
        if not _matches_vocabulary(selected_text, vocabulary_value):
            continue

        # TODO: allow media to be played if possible
        dictionary_entry = {
            field_name: field_value
            for field_name in note.keys()
            if field_name != source_field_name
            and (field_value := strip_html(note[field_name]).strip())
        }
        if dictionary_entry:
            matching_entries.setdefault(vocabulary_value, []).append(dictionary_entry)

    return matching_entries
