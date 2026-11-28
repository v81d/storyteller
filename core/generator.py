from collections.abc import Sequence

from ..providers.base import BaseProvider, ProviderError
from .prompt_builder import build_prompt


def generate_reading_passage(
    provider: BaseProvider,
    familiar_words: Sequence[str],
    learning_words: Sequence[str],
    target_language: str,
    cefr_level: str,
    passage_length_words: int,
    theme: str = "",
    max_tokens: int = 16384,
    max_familiar_words: int = 80,
    max_learning_words: int = 40,
) -> str:
    if max_familiar_words < 0 or max_learning_words < 0:
        raise ValueError("Vocabulary limits cannot be negative.")

    prompt = build_prompt(
        familiar_words=familiar_words[:max_familiar_words],
        learning_words=learning_words[:max_learning_words],
        target_language=target_language,
        cefr_level=cefr_level,
        passage_length_words=passage_length_words,
        theme=theme,
    )

    passage_text = provider.generate(prompt, max_tokens=max_tokens).strip()
    if not passage_text:
        raise ProviderError("The provider returned an empty passage.")

    return passage_text
