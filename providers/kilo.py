import json
import socket
import urllib.error
import urllib.request

from .base import BaseProvider, ProviderError


class KiloProvider(BaseProvider):
    CHAT_COMPLETIONS_URL = "https://ai-gateway.kilo.ai/api/v1/chat/completions"
    MODELS_URL = "https://ai-gateway.kilo.ai/api/v1/models"
    DEFAULT_REASONING_EFFORT = "none"

    def __init__(
        self,
        temperature: float | None = None,
        timeout_seconds: float = 90,
    ):
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds

    def generate(self, prompt: str, model: str, max_tokens: int = 16384) -> str:
        """
        Generate a passage using the Kilo endpoint.

        Args:
            prompt (str): The instructions and vocabulary for the passage.
            model (str): The model ID to use for generation.
            max_tokens (int): The maximum number of response tokens.

        Returns:
            str: The generated passage text.

        Raises:
            ProviderError: The request failed or the response is invalid.
        """

        if not prompt.strip():
            # should not happen in this add-on
            raise ProviderError("The prompt is empty.")
        if max_tokens <= 0:
            raise ProviderError("The maximum token count must be positive.")
        if self.timeout_seconds <= 0:
            raise ProviderError("The request timeout must be positive.")

        request_payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "reasoning_effort": self.DEFAULT_REASONING_EFFORT,
            **(
                {"temperature": self.temperature}
                if self.temperature is not None
                else {}
            ),  # temperature if self.temperature exists
            "stream": False,
        }
        request = urllib.request.Request(
            self.CHAT_COMPLETIONS_URL,
            data=json.dumps(request_payload).encode("utf-8"),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                response_bytes = response.read()
            response_body = response_bytes.decode("utf-8")
        except urllib.error.HTTPError as error:
            error_body = error.read(4096).decode("utf-8", errors="replace")
            detail = self._get_error_detail(error_body)

            # all should be retryable:
            # 408 - timeout
            # 429 - rate limit
            # 500 - server error
            # 502 - bad gateway
            # 503 - service unavailable
            # 504 - gateway timeout
            retryable_status_codes = {408, 429, 500, 502, 503, 504}

            raise ProviderError(
                f"Kilo returned HTTP {error.code}: {detail}",
                status_code=error.code,
                retryable=error.code in retryable_status_codes,
            ) from error
        except urllib.error.URLError as error:
            # timeout
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                message = (
                    f"Kilo did not respond within {self.timeout_seconds:g} seconds."
                )
                raise ProviderError(message, retryable=True) from error

            raise ProviderError(
                f"Could not connect to Kilo: {error.reason}", retryable=True
            ) from error
        except TimeoutError as error:
            # also timeout
            message = f"Kilo did not respond within {self.timeout_seconds:g} seconds."
            raise ProviderError(message, retryable=True) from error
        except OSError as error:
            raise ProviderError(
                f"A network error prevented the Kilo request: {error}",
                retryable=True,
            ) from error
        except UnicodeDecodeError as error:
            # invalid response
            # probably a Kilo problem if it somehow happens
            raise ProviderError(
                "Kilo returned a response that was not valid UTF-8."
            ) from error

        try:
            response_data = json.loads(response_body)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            # probably a Kilo problem as well
            message = "Kilo returned a response that was not valid JSON."
            raise ProviderError(message) from error

        if not isinstance(response_data, dict):
            raise ProviderError("Kilo returned an unexpected response format.")

        choices = response_data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderError("Kilo returned no passage choices.")

        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            raise ProviderError("Kilo returned an unexpected choice format.")

        message = first_choice.get("message")
        if not isinstance(message, dict):
            raise ProviderError("Kilo returned no message in its first choice.")

        finish_reason = first_choice.get("finish_reason")
        response_model = response_data.get("model")
        response_identifier = response_data.get("id")
        usage_data = response_data.get("usage")
        completion_tokens: int | None = None

        if isinstance(usage_data, dict):
            reported_completion_tokens = usage_data.get("completion_tokens")
            if isinstance(reported_completion_tokens, int) and not isinstance(
                reported_completion_tokens, bool
            ):
                completion_tokens = reported_completion_tokens

        passage_text = message.get("content")
        if not isinstance(passage_text, str) or not passage_text.strip():
            diagnostic_details: list[str] = []

            if passage_text is None:
                diagnostic_details.append("message.content was null")
            elif not isinstance(passage_text, str):
                diagnostic_details.append(
                    f"message.content was {type(passage_text).__name__}"
                )
            else:
                diagnostic_details.append("message.content was blank")

            if isinstance(finish_reason, str) and finish_reason:
                if finish_reason == "length":
                    diagnostic_details.append(
                        "the response reached its output token limit"
                    )
                elif finish_reason == "content_filter":
                    diagnostic_details.append(
                        "the response was stopped by a content filter"
                    )
                elif finish_reason == "tool_calls":
                    diagnostic_details.append(
                        "the response ended with a tool call instead of passage text"
                    )
                else:
                    diagnostic_details.append(f"finish_reason={finish_reason}")

            if isinstance(response_model, str) and response_model:
                diagnostic_details.append(f"model={response_model}")
            if completion_tokens is not None:
                diagnostic_details.append(f"completion_tokens={completion_tokens}")
            if isinstance(response_identifier, str) and response_identifier:
                diagnostic_details.append(f"response_id={response_identifier}")

            raise ProviderError(
                "Kilo returned no passage text (" + "; ".join(diagnostic_details) + ")."
            )

        return passage_text.strip()

    def get_models(self) -> list[str]:
        """
        Get a list of available models from Kilo.

        Returns:
            list[str]: The available model names.

        Raises:
            ProviderError: The request failed or the response is invalid.
        """

        request = urllib.request.Request(
            self.MODELS_URL,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            method="GET",
        )

        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                response_bytes = response.read()
            response_body = response_bytes.decode("utf-8")
        except Exception as error:
            raise ProviderError(
                f"Could not get a list of models from Kilo: {error}",
                retryable=True,
            )

        try:
            response_data = json.loads(response_body)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            message = "Kilo returned a response that was not valid JSON."
            raise ProviderError(message) from error

        if not isinstance(response_data, dict):
            raise ProviderError("Kilo returned an unexpected response format.")

        models = response_data.get("data")
        if not isinstance(models, list) or not models:
            raise ProviderError("Kilo returned no models.")

        def is_valid_model(model: dict) -> bool:
            # must have an id
            if not model.get("id"):
                return False

            # must be free
            if not model.get("isFree"):
                return False

            architecture = model.get("architecture", {})

            # must accept text input
            if not "text" in architecture.get("input_modalities", []):
                return False

            # must produce text output
            if not "text" in architecture.get("output_modalities", []):
                return False

            return True

        return [model.get("id") for model in models if is_valid_model(model)]

    @staticmethod
    def _get_error_detail(error_body: str) -> str:
        """
        Get a message from an error response.

        Args:
            error_body (str): The error response body.

        Returns:
            str: The extracted error message.
        """

        try:
            error_data = json.loads(error_body)
        except json.JSONDecodeError:
            error_data = None

        if isinstance(error_data, dict):
            error_info = error_data.get("error")
            if isinstance(error_info, dict):
                error_message = error_info.get("message")
                if isinstance(error_message, str) and error_message.strip():
                    return error_message.strip()[:400]

        return error_body.strip()[:400] or "No details were provided."
