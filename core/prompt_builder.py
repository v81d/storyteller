from collections.abc import Sequence


def build_prompt(
    familiar_words: Sequence[str],
    learning_words: Sequence[str],
    target_language: str,
    cefr_level: str,
    passage_length_words: int,
    formality: str,
    style: str,
    theme: str,
) -> str:
    """
    Create the prompt for one reading passage.

    Args:
        familiar_words (Sequence[str]): The words marked as familiar.
        learning_words (Sequence[str]): The words to review.
        target_language (str): The language requested for the passage.
        cefr_level (str): The CEFR level of the passage.
        passage_length_words (int): The approximate length of the passage.
        formality (str): The formality of the passage.
        style (str): The style of the passage.
        theme (str): The theme of the passage.

    Returns:
        str: The complete prompt to send.
    """

    passage_theme = (
        theme.strip() or "Pick a unique (less predictable) and engaging topic."
    )
    requested_language = target_language.strip()
    language_instruction = (
        # language is optional
        f"Write a natural passage in {requested_language} at CEFR level {cefr_level}."
        if requested_language
        else (
            f"Write a natural passage in the language of the provided vocabulary at CEFR level {cefr_level}."
        )
    )

    return f"""
{language_instruction}

Approximate length: {passage_length_words} words
Formality: {formality}
Style: {style}
Theme: {passage_theme}

Vocabulary the learner is already familiar with: {familiar_words}
Vocabulary the learner should practice: {learning_words}

Use the learning vocabulary naturally, with grammar that fits the passage.
Use familiar vocabulary for contextual sentences.
Try not to use too many unfamiliar words and grammar outside of the CEFR level.
Keep the passage engaging; add a lot of variation.
Preserve correct spelling. Strip away unnecessary annotative marks in the vocabulary, and do not add any formatting marks.
Return only the reading passage with no introduction, explanation, or unrelated text.
"""
