"""Core LLM service abstraction for the Cereal Terminal AI engine.

This module defines the ``ILLMService`` interface — the single point of
abstraction through which every higher-level component interacts with a
Large Language Model.  By programming against this interface rather than a
concrete implementation, the system honours the **Dependency Inversion
Principle**: high-level business logic depends on an abstraction, and
concrete adapters (OpenAI, HuggingFace, local GGUF, …) are injected at
composition-root time.

Typical usage::

    class OpenAIAdapter(ILLMService):
        def generate_response(self, prompt: str) -> str: ...
        def get_model_name(self) -> str: ...

    service: ILLMService = OpenAIAdapter(api_key=...)
"""

from __future__ import annotations

import abc


class ILLMService(abc.ABC):
    """Abstract contract every LLM back-end must satisfy.

    Implementing classes are responsible for managing their own
    authentication, rate-limiting, retries, and token budgets.  This
    interface intentionally exposes only the *minimal* surface required
    by domain and application services so that swapping providers is a
    one-line configuration change.
    """

    # ------------------------------------------------------------------
    # Abstract methods
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def generate_response(self, prompt: str) -> str:
        """Send *prompt* to the underlying model and return its response.

        Parameters
        ----------
        prompt:
            A fully-formed prompt string (system + user context already
            merged by the caller).

        Returns
        -------
        str
            The model's raw textual completion.

        Raises
        ------
        RuntimeError
            If the underlying provider is unreachable or returns an
            unrecoverable error after exhausting retries.
        """

    @abc.abstractmethod
    def get_model_name(self) -> str:
        """Return the canonical identifier of the active model.

        Examples: ``'gpt-4o'``, ``'mistralai/Mistral-7B-Instruct-v0.3'``.

        Returns
        -------
        str
            A human-readable model identifier suitable for logging and
            audit trails.
        """
