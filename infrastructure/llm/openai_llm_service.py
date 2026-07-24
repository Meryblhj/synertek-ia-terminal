"""OpenAI LLM service — placeholder implementation.

This module provides a **drop-in replacement** for
:class:`HuggingFaceLLMService`.  Because both classes satisfy the
:class:`~domain.interfaces.illm_service.ILLMService` contract, switching
between providers requires only a single change at the composition root
(or in the DI container configuration).

Activation checklist
--------------------
1. ``pip install openai``
2. Set the ``OPENAI_API_KEY`` environment variable (or pass it to the
   constructor).
3. Uncomment the marked lines in ``__init__`` and ``generate_response``.
4. Remove the ``NotImplementedError`` guard.

Environment
-----------
OPENAI_API_KEY : str
    OpenAI API key.  Loaded automatically from ``.env`` when the
    ``api_key`` constructor parameter is not supplied.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv

from domain.interfaces.illm_service import ILLMService

load_dotenv(override=True)

logger = logging.getLogger(__name__)


class OpenAILLMService(ILLMService):
    """LLM service backed by the OpenAI Chat Completions API.

    This is a **placeholder** implementation.  All wiring is in place so
    that activating it requires only uncommenting a handful of lines and
    installing the ``openai`` package.

    The class honours the same ``ILLMService`` interface as
    :class:`~infrastructure.llm.huggingface_llm_service.HuggingFaceLLMService`,
    making it a true drop-in replacement suitable for dependency injection.

    Parameters
    ----------
    model:
        OpenAI model name (e.g. ``gpt-4o``, ``gpt-4o-mini``).
    api_key:
        Optional API key.  Falls back to the ``OPENAI_API_KEY`` env var.
    max_tokens:
        Maximum number of tokens the model may generate per request.
    temperature:
        Sampling temperature — higher values increase randomness.
    """

    def __init__(
        self,
        model: str = "gpt-4o",
        api_key: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.7,
    ) -> None:
        self._model = model
        self._api_key = api_key or os.getenv("OPENAI_API_KEY")
        self._max_tokens = max_tokens
        self._temperature = temperature

        if not self._api_key:
            logger.warning(
                "No OpenAI API key found.  Set OPENAI_API_KEY in your "
                "environment or pass api_key explicitly."
            )

        # Uncomment when ready:
        # from openai import OpenAI
        # self._client = OpenAI(api_key=self._api_key)

        logger.info(
            "OpenAILLMService initialised (placeholder) — model=%s, "
            "max_tokens=%d, temperature=%.2f",
            self._model,
            self._max_tokens,
            self._temperature,
        )

    # ------------------------------------------------------------------
    # ILLMService implementation
    # ------------------------------------------------------------------

    def generate_response(self, prompt: str) -> str:
        """Generate a text response from the OpenAI model.

        .. warning::

           This method is **not yet active**.  Calling it raises
           ``NotImplementedError`` until the ``openai`` package is
           installed and the commented-out code is enabled.

        Parameters
        ----------
        prompt:
            The full prompt string (system + context + user message).

        Returns
        -------
        str
            The model's generated text.

        Raises
        ------
        NotImplementedError
            Always — until the implementation is activated.
        """
        raise NotImplementedError(
            "OpenAI integration pending.  "
            "Activate by installing openai and providing OPENAI_API_KEY."
        )

        # ------------------------------------------------------------------
        # Full implementation — uncomment when ready:
        # ------------------------------------------------------------------
        # logger.debug(
        #     "Generating response — model=%s, prompt_length=%d chars",
        #     self._model,
        #     len(prompt),
        # )
        # try:
        #     completion = self._client.chat.completions.create(
        #         model=self._model,
        #         messages=[
        #             {"role": "system", "content": "You are a helpful assistant."},
        #             {"role": "user", "content": prompt},
        #         ],
        #         max_tokens=self._max_tokens,
        #         temperature=self._temperature,
        #     )
        #     response = completion.choices[0].message.content or ""
        #     logger.info(
        #         "Response received — %d chars from %s",
        #         len(response),
        #         self._model,
        #     )
        #     return response
        #
        # except Exception:
        #     logger.exception(
        #         "OpenAI chat completion failed for model %s",
        #         self._model,
        #     )
        #     return (
        #         f"[Error] Failed to generate a response from {self._model}.  "
        #         "Please check the logs for details."
        #     )

    def get_model_name(self) -> str:
        """Return the OpenAI model name."""
        return self._model
