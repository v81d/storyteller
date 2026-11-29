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
    def generate(self, prompt: str, model: str, max_tokens: int = 16384) -> str:
        raise NotImplementedError("Provider subclasses must implement generate().")

    def get_models(self) -> list[str]:
        raise NotImplementedError("Provider subclasses must implement get_models().")
