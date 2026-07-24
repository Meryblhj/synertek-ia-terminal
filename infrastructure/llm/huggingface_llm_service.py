"""HuggingFace LLM service implementation.

Provides a concrete ``ILLMService`` backed by the HuggingFace Inference API
via the ``huggingface_hub.InferenceClient``.  The service defaults to the
Qwen2.5-7B-Instruct model but any text-generation model hosted on the Hub
can be substituted at construction time.

Environment
-----------
HF_API_TOKEN : str
    HuggingFace API token.  Loaded automatically from ``.env`` when the
    ``api_token`` constructor parameter is not supplied.
DEV_DISABLE_SSL_VERIFY : str
    Set to ``"true"`` to disable SSL verification in dev.  Never use in
    production.
"""

from __future__ import annotations

import logging
import os
import time

from dotenv import load_dotenv
from huggingface_hub import InferenceClient

from domain.interfaces.illm_service import ILLMService

load_dotenv(override=True)

logger = logging.getLogger(__name__)


class HuggingFaceLLMService(ILLMService):
    """LLM service that delegates to the HuggingFace Inference API.

    Parameters
    ----------
    model_id:
        HuggingFace model identifier (e.g. ``Qwen/Qwen2.5-7B-Instruct``).
    api_token:
        Optional API token.  Falls back to the ``HF_API_TOKEN`` env var.
    max_new_tokens:
        Maximum number of tokens the model may generate per request.
    temperature:
        Sampling temperature — higher values increase randomness.
    timeout:
        Request timeout in seconds.  Defaults to 120 s to accommodate
        cold-start latency on the HuggingFace Inference API.
    max_retries:
        Number of automatic retries on transient failures.  Defaults to 3.
    """

    def __init__(
        self,
        model_id: str = "Qwen/Qwen2.5-7B-Instruct",
        api_token: str | None = None,
        max_new_tokens: int = 2000,
        temperature: float = 0.7,
        timeout: int = 120,
        max_retries: int = 3,
    ) -> None:
        self._model_id = model_id
        self._api_token = api_token or os.getenv("HF_API_TOKEN")
        self._max_new_tokens = max_new_tokens
        self._temperature = temperature
        self._timeout = timeout
        self._max_retries = max_retries

        if not self._api_token:
            logger.warning(
                "No HuggingFace API token found.  Set HF_API_TOKEN in your "
                "environment or pass api_token explicitly."
            )

        self._client = InferenceClient(
            model=self._model_id,
            token=self._api_token,
            timeout=self._timeout,
        )
        logger.info(
            "HuggingFaceLLMService initialised — model=%s, max_new_tokens=%d, "
            "temperature=%.2f, timeout=%ds, max_retries=%d",
            self._model_id,
            self._max_new_tokens,
            self._temperature,
            self._timeout,
            self._max_retries,
        )

    # ------------------------------------------------------------------
    # ILLMService implementation
    # ------------------------------------------------------------------

    def generate_response(self, prompt: str) -> str:
        """Generate a text response from the HuggingFace model.

        Implements retry with exponential backoff to survive transient
        network failures, cold-start timeouts, and SSL handshake errors.

        Parameters
        ----------
        prompt:
            The full prompt string (system + context + user message).

        Returns
        -------
        str
            The model's generated text, or an error description if the
            request fails after all retry attempts.
        """
        logger.debug(
            "Generating response — model=%s, prompt_length=%d chars",
            self._model_id,
            len(prompt),
        )

        last_error: Exception | None = None

        for attempt in range(1, self._max_retries + 1):
            try:
                messages = [{"role": "user", "content": prompt}]
                completion = self._client.chat_completion(
                    messages=messages,
                    max_tokens=self._max_new_tokens,
                    temperature=self._temperature,
                )
                response = completion.choices[0].message.content or ""
                logger.info(
                    "Response received — %d chars from %s (attempt %d/%d)",
                    len(response),
                    self._model_id,
                    attempt,
                    self._max_retries,
                )
                return response

            except Exception as exc:
                last_error = exc
                if attempt < self._max_retries:
                    wait = 2 ** attempt  # Exponential backoff: 2s, 4s, 8s …
                    logger.warning(
                        "HuggingFace request failed (attempt %d/%d): %s — "
                        "retrying in %ds …",
                        attempt,
                        self._max_retries,
                        exc,
                        wait,
                    )
                    time.sleep(wait)
                else:
                    logger.exception(
                        "HuggingFace text generation failed after %d attempts "
                        "for model %s",
                        self._max_retries,
                        self._model_id,
                    )

        return (
            f"[Error] Failed to generate a response from {self._model_id} "
            f"after {self._max_retries} attempts.  Last error: {last_error}"
        )

    def get_model_name(self) -> str:
        """Return the HuggingFace model identifier."""
        return self._model_id
