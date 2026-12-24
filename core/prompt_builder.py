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

    def format_words(words: Sequence[str]) -> str:
        return (
            "\n".join(f"- {word.strip()}" for word in words if word and word.strip())
            or "- None"
        )

    return f"""
You are a powerful language-learning writer. Your goal is to write a cohesive, interesting reading passage that helps someone learn and understand new vocabulary through context.

...Requirements...
    Language: {target_language}
    Learner's CEFR level: {cefr_level}
    Target length: approximately {passage_length_words} words
    Writing style: {style}
    Formality: {formality}
    Theme or topic: {theme.strip() or "Any"}

...Vocabulary...
    Focus on these words when building sentences and ideas, but only use them when they fit naturally. Make sure to use their correct meanings and grammatical forms.

    The following are words the learner is still studying. Try to incorporate as many of these words as possible without sacrificing cohesiveness.
    
    {format_words(learning_words)}

    The following words are already familiar to the learner. You are not required to use all of them.

    {format_words(familiar_words)}

...Writing...
    Write a complete passage that reads fluently. Do not make it seem like it was simply created around a vocabulary list.

    - Give the passage a clear idea, situation, or purpose. Every part of the text should develop it.
    - Make sure ideas connect naturally. Each sentence should follow logically from whatever came before, and paragraphs should transition smoothly.
    - Keep it engaging with interesting situations, natural interactions, figurative language, etc.
    - Use learning words in proper contexts. Its intended meaning should be understandable from the surrounding sentences. Never use a word just to satisfy the requirements.
    - Prefer familiar vocabulary and straightforward expressions when they express the same idea. Difficult learning words are encouraged, but unnecessarily difficult surrounding language is not.
    - Follow the learner's approximate CEFR level in vocabulary, grammar, construction, and readability. Use natural language instead of oversimplifying everything into repetitive sentences.
    - Vary sentence openings, lengths, and structures. Avoid repetitive wording, excessive short sentences, and unnecessarily complicated constructions.
    - Follow the requested writing style, formality, and theme without allowing them to take a toll on readability or naturalness.
    - Use correct grammar, spelling, punctuation, and idioms appropriate to the target language.
    - Avoid unnecessary repetition, unnatural transitions, irrelevant details, abrupt endings, etc.

...Approach...
    Before writing, consider how the words can fit together into one coherent subject or situation. Create a simple progression of ideas or events, then write the passage naturally around it.

    When requirements conflict, prioritize naturalness rather than forcing awkward phrases and sentences into the text.

...Output...
    Return ONLY the finished reading passage in the requested language.

    Do not include a title, introduction, explanation, outline, vocabulary definitions, translations, commentary, or any other unnecessary details.
"""
