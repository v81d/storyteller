class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        retryable: bool = False,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class BaseProvider:
    def generate(self, prompt: str, max_tokens: int = 16384) -> str:
        raise NotImplementedError("Provider subclasses must implement generate().")


# TODO: add https://oai.aihorde.net as a secondary provider
