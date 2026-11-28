from dataclasses import dataclass
from enum import Enum

NEW_QUEUE = 0
LEARNING_QUEUE_VALUES = frozenset({1, 3, 4})

REVIEWS_FOR_FULL_EXPERIENCE = 8
DAYS_FOR_FULL_INTERVAL_CREDIT = 21
FAMILIAR_SCORE_THRESHOLD = 0.80
LEARNING_SCORE_THRESHOLD = 0.30


class FamiliarityCategory(str, Enum):
    FAMILIAR = "Familiar"
    LEARNING = "Learning"
    UNFAMILIAR = "Unfamiliar"


@dataclass(frozen=True)
class CardProgress:
    """
    The review summary for one card.

    Attributes:
        review_count (int): The number of times the card has been answered.
        lapse_count (int): The number of times the card has lapsed.
        interval_days (float): The current card interval, expressed in days.
        queue (int): The queue value describing the card's current state.
    """

    review_count: int
    lapse_count: int
    interval_days: float
    queue: int


@dataclass(frozen=True)
class FamiliarityEstimate:
    """
    The estimated familiarity for one vocabulary item.

    Attributes:
        category (FamiliarityCategory): The familiarity category assigned to the item.
        score (float): The score from 0.0 (least familiar) to 1.0 (most familiar).
    """

    category: FamiliarityCategory
    score: float
