"""LangChain adapter for the HuggingFace Inference API.

Exposes the HuggingFace-hosted model (Qwen2.5 / Mistral) as a LangChain
``ChatModel`` so that it can be used with LangChain's agent framework,
tool-calling pipeline, and memory management.

Environment
-----------
HF_API_TOKEN : str
    HuggingFace API token — loaded from ``.env`` automatically.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint

load_dotenv()

logger = logging.getLogger(__name__)


def create_chat_model(
    model_id: str = "Qwen/Qwen2.5-7B-Instruct",
    max_new_tokens: int = 2000,
    temperature: float = 0.7,
) -> ChatHuggingFace:
    """Create a LangChain ChatModel backed by the HuggingFace Inference API.

    Parameters
    ----------
    model_id:
        HuggingFace model identifier.  Defaults to Qwen2.5-7B-Instruct.
        Can be switched to ``mistralai/Mistral-7B-Instruct-v0.3`` or any
        compatible chat model.
    max_new_tokens:
        Maximum number of tokens the model may generate per request.
    temperature:
        Sampling temperature — higher values increase randomness.

    Returns
    -------
    ChatHuggingFace
        A LangChain-compatible chat model ready for agent integration.
    """
    hf_token = os.getenv("HF_API_TOKEN")
    if not hf_token:
        logger.warning(
            "No HuggingFace API token found.  Set HF_API_TOKEN in your "
            "environment or .env file."
        )

    # --- Step 1: Create the HuggingFace LLM endpoint ---
    llm = HuggingFaceEndpoint(
        repo_id=model_id,
        huggingfacehub_api_token=hf_token,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        task="text-generation",
    )

    # --- Step 2: Wrap it as a ChatModel for structured agent use ---
    chat_model = ChatHuggingFace(
        llm=llm,
        model_id=model_id,
        verbose=True,
    )

    logger.info(
        "LangChain ChatHuggingFace created — model=%s, max_tokens=%d, temp=%.2f",
        model_id,
        max_new_tokens,
        temperature,
    )

    return chat_model
