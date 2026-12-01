import random
from collections.abc import Sequence

from ..providers.base import BaseProvider, ProviderError
from .prompt_builder import build_prompt


def generate_reading_passage(
    provider: BaseProvider,
    model: str,
    familiar_words: Sequence[str],
    learning_words: Sequence[str],
    target_language: str,
    cefr_level: str,
    passage_length_words: int,
    formality: str,
    style: str,
    theme: str,
    max_tokens: int = 16384,
    max_familiar_words: int = 80,
    max_learning_words: int = 40,
) -> str:
    """
    Create the passage prompt and send it to a provider.

    Args:
        provider (BaseProvider): The provider used for making the passage.
        model (str): The model ID to use for generation.
        familiar_words (Sequence[str]): The words marked as familiar.
        learning_words (Sequence[str]): The words to review.
        target_language (str): The language of the passage.
        cefr_level (str): The CEFR level of the passage.
        passage_length_words (int): The approximate length of the passage.
        formality (str): The formality of the passage.
        style (str): The style of the passage.
        theme (str): The theme of the passage.
        max_tokens (int): The response token limit.
        max_familiar_words (int): The maximum number of familiar words sent in the prompt.
        max_learning_words (int): The maximum number of learning words sent in the prompt.

    Returns:
        str: The generated reading passage.

    Raises:
        ProviderError: The provider failed or returns no passage.
        ValueError: A vocabulary limit was negative.
    """

    if max_familiar_words < 0 or max_learning_words < 0:
        raise ValueError("Vocabulary limits cannot be negative.")

    prompt = build_prompt(
        familiar_words=random.sample(
            familiar_words, min(len(familiar_words), max_familiar_words)
        ),
        learning_words=random.sample(
            learning_words, min(len(familiar_words), max_learning_words)
        ),
        target_language=target_language,
        cefr_level=cefr_level,
        passage_length_words=passage_length_words,
        formality=formality,
        style=style,
        theme=theme,
    )

    passage_text = provider.generate(prompt, model=model, max_tokens=max_tokens).strip()
    if not passage_text:
        raise ProviderError("The provider returned an empty passage.")

    return passage_text
