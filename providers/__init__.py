from .ai_horde import AIHordeProvider
from .kilo import KiloProvider

PROVIDERS = {
    "Kilo": {"class": KiloProvider, "homepage": "https://kilo.ai"},
    "AI Horde": {"class": AIHordeProvider, "homepage": "https://aihorde.net"},
}
