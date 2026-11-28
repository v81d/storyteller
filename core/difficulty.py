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


def estimate_card_familiarity(card_progress: CardProgress) -> FamiliarityEstimate:
    """
    Estimate a card's familiarity using its progress.

    Args:
        card_progress (CardProgress): Progress data for one card.

    Returns:
        FamiliarityEstimate: The category and score estimated for the card.
    """

    if card_progress.queue == NEW_QUEUE:  # new cards -> unfamiliar
        return FamiliarityEstimate(FamiliarityCategory.UNFAMILIAR, 0.0)

    # if never reviewed, categorize the card based on the queue value
    if card_progress.review_count <= 0:
        category = (
            FamiliarityCategory.LEARNING
            if card_progress.queue in LEARNING_QUEUE_VALUES
            else FamiliarityCategory.UNFAMILIAR
        )
        return FamiliarityEstimate(category, 0.0)

    successful_reviews = max(
        # lapse = when you forget a card you learned already (pressing Again)
        # successful reviews = # of times you review without lapsing
        card_progress.review_count - card_progress.lapse_count,
        0,
    )
    success_rate = successful_reviews / card_progress.review_count
    review_experience = min(
        card_progress.review_count / REVIEWS_FOR_FULL_EXPERIENCE,
        1.0,
    )
    interval_strength = min(
        max(card_progress.interval_days, 0.0) / DAYS_FOR_FULL_INTERVAL_CREDIT,
        1.0,
    )

    # NOTE: formula for score calculation
    score = 0.45 * success_rate + 0.35 * review_experience + 0.20 * interval_strength

    if card_progress.queue in LEARNING_QUEUE_VALUES:
        category = FamiliarityCategory.LEARNING
    elif score >= FAMILIAR_SCORE_THRESHOLD:
        category = FamiliarityCategory.FAMILIAR
    elif score >= LEARNING_SCORE_THRESHOLD:
        category = FamiliarityCategory.LEARNING
    else:
        category = FamiliarityCategory.UNFAMILIAR

    return FamiliarityEstimate(category, round(score, 3))
