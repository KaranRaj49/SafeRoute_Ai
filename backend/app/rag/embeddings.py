"""Embedding provider factory for the RAG Knowledge Base."""

from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError


def build_embedding_function(settings: Settings) -> Embeddings:
    """Create OpenAIEmbeddings instance from runtime settings."""
    if not settings.OPENAI_API_KEY or settings.OPENAI_API_KEY == "sk-replace-with-your-key":
        raise ExternalServiceUnavailableError(
            "openai",
            "OPENAI_API_KEY is not configured for embedding generation.",
            retryable=False,
        )
    return OpenAIEmbeddings(
        model=settings.OPENAI_EMBEDDING_MODEL,
        api_key=SecretStr(settings.OPENAI_API_KEY),
    )

