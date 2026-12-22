from enum import Enum

from .ai_horde import AIHordeProvider
from .custom_openai import CustomOpenAiProvider
from .kilo import KiloProvider


class ProviderType(Enum):
    BUILT_IN_PROVIDER = 1
    CUSTOM_OPENAI_PROVIDER = 2


PROVIDERS = {
    "Kilo": {
        "type": ProviderType.BUILT_IN_PROVIDER,
        "class": KiloProvider,
        "homepage": "https://kilo.ai",
    },
    "AI Horde": {
        "type": ProviderType.BUILT_IN_PROVIDER,
        "class": AIHordeProvider,
        "homepage": "https://aihorde.net",
    },
    "Custom (OpenAI-Compatible)": {
        "type": ProviderType.CUSTOM_OPENAI_PROVIDER,
        "class": CustomOpenAiProvider,
    },
}
