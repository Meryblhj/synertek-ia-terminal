"""LangChain adapter for the Groq API.

Exposes the Groq-hosted model (qwen-2.5-32b or llama-3.3-70b-versatile) as a LangChain
``ChatModel`` so that it can be used with LangChain's agent framework,
tool-calling pipeline, and memory management.

Environment
-----------
GROQ_API_KEY : str
    Groq API key — loaded from ``.env`` automatically.
DEV_DISABLE_SSL_VERIFY : str
    Set to ``"true"`` in ``.env`` to disable SSL certificate verification
    for local development behind corporate proxies.  **Never use in
    production.**
"""

from __future__ import annotations

import logging
import os
import ssl
import warnings

from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv(override=True)

logger = logging.getLogger(__name__)


# ── SSL bypass for local dev environments ────────────────────────────────
def _configure_ssl_for_dev() -> None:
    """Disable SSL verification when ``DEV_DISABLE_SSL_VERIFY=true``.

    This works around ``_ssl.c:1063: The handshake operation timed out``
    errors that occur on corporate networks or behind proxies that
    intercept TLS traffic.

    **WARNING**: This should NEVER be active in production.
    """
    flag = os.getenv("DEV_DISABLE_SSL_VERIFY", "").strip().lower()
    if flag not in ("true", "1", "yes"):
        return

    logger.warning(
        "⚠️  DEV_DISABLE_SSL_VERIFY is ON — SSL certificate verification "
        "is DISABLED.  Do NOT use this in production."
    )

    # Environment variables respected by requests / urllib3 / curl
    os.environ["CURL_CA_BUNDLE"] = ""
    os.environ["REQUESTS_CA_BUNDLE"] = ""

    # Suppress the InsecureRequestWarning flood
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    warnings.filterwarnings("ignore", message="Unverified HTTPS request")


# Run once at import time
_configure_ssl_for_dev()


def create_chat_model(
    model_id: str = "llama-3.1-8b-instant",
    max_new_tokens: int = 800,
    temperature: float = 0.7,
    timeout: int = 120,
) -> ChatGroq:
    """Create a LangChain ChatModel backed by the Groq API.

    Parameters
    ----------
    model_id:
        Groq model identifier. Defaults to qwen-2.5-32b.
        Can be switched to ``llama-3.3-70b-versatile`` or any
        compatible chat model.
    max_new_tokens:
        Maximum number of tokens the model may generate per request.
    temperature:
        Sampling temperature — higher values increase randomness.
    timeout:
        Request timeout in seconds for each LLM call.

    Returns
    -------
    ChatGroq
        A LangChain-compatible chat model ready for agent integration.
    """
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    if not groq_api_key or not groq_api_key.startswith("gsk_") or "your_groq_key" in groq_api_key:
        raise ValueError(
            "No valid Groq API key found. Please set GROQ_API_KEY in your "
            "environment or .env file (it must start with 'gsk_' and be a real key)."
        )

    # Wrap it as a ChatModel for structured agent use
    chat_model = ChatGroq(
        api_key=groq_api_key,
        model=model_id,
        temperature=temperature,
        max_tokens=max_new_tokens,
        timeout=timeout,
    )

    logger.info(
        "LangChain ChatGroq created — model=%s, max_tokens=%d, "
        "temp=%.2f, timeout=%ds",
        model_id,
        max_new_tokens,
        temperature,
        timeout,
    )

    return chat_model

