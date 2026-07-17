"""
services/llm_service.py — Singleton LLM service supporting Ollama and OpenAI-compatible providers (like LGE EXACODE).
"""

from __future__ import annotations

import logging
from typing import Any, AsyncGenerator, List

from langchain_core.messages import BaseMessage
from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)


class LLMService:
    """
    Singleton wrapper supporting ChatOllama and ChatOpenAI.

    Usage:
        from services.llm_service import get_llm_service
        service = get_llm_service()
        service.configure(provider, base_url, model, api_key)
        llm = service.get_llm()
    """

    _instance: LLMService | None = None

    def __new__(cls) -> "LLMService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._llm = None
            cls._instance._provider = "ollama"
            cls._instance._base_url = "http://localhost:11434"
            cls._instance._model = "qwen3.5:4b"
            cls._instance._api_key = None
            cls._instance._configured = False
        return cls._instance

    # ── Configuration ─────────────────────────────────────────────────────────

    def configure(
        self,
        provider: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
    ) -> None:
        """
        Configure and initialise the LLM instance.
        """
        self._provider = provider.lower()
        self._base_url = base_url
        self._model = model
        self._api_key = api_key

        if self._provider == "exacode":
            self._llm = ChatOpenAI(
                openai_api_base=base_url,
                openai_api_key=api_key or "noop",
                model_name=model,
                temperature=0.7,
                max_tokens=2048,
            )
        else:
            self._llm = ChatOllama(
                base_url=base_url,
                model=model,
                temperature=0.7,
                num_predict=2048,
            )
        self._configured = True
        logger.info(
            "LLM service configured: provider=%s model=%s base_url=%s",
            self._provider,
            model,
            base_url,
        )

    # ── Accessors ─────────────────────────────────────────────────────────────

    def get_llm(self) -> BaseChatModel:
        """
        Return the underlying chat model instance.
        """
        if not self._configured or self._llm is None:
            raise RuntimeError(
                "LLMService is not configured. Call configure() first."
            )
        return self._llm

    def is_configured(self) -> bool:
        """Return True if the service has been configured."""
        return self._configured

    # ── Generation ────────────────────────────────────────────────────────────

    def generate(
        self, messages: List[BaseMessage], model_override: str | None = None
    ) -> str:
        """
        Generate a response synchronously.
        """
        llm = self._get_llm_for_model(model_override)
        try:
            response = llm.invoke(messages)
            return response.content
        except Exception as exc:
            logger.error("LLM generation failed: %s", exc)
            raise

    async def stream_response(
        self, messages: List[BaseMessage], model_override: str | None = None
    ) -> AsyncGenerator[str, None]:
        """
        Stream a response asynchronously, yielding text chunks.
        """
        llm = self._get_llm_for_model(model_override)
        try:
            async for chunk in llm.astream(messages):
                if chunk.content:
                    yield chunk.content
        except Exception as exc:
            logger.error("LLM streaming failed: %s", exc)
            raise

    def _get_llm_for_model(self, model_override: str | None) -> BaseChatModel:
        """
        Return the default LLM or a temporary one for the given model override.
        """
        if not model_override or model_override == self._model:
            return self.get_llm()

        logger.debug(
            "Model override: using '%s' instead of '%s'",
            model_override,
            self._model,
        )
        if self._provider == "exacode":
            return ChatOpenAI(
                openai_api_base=self._base_url,
                openai_api_key=self._api_key or "noop",
                model_name=model_override,
                temperature=0.7,
                max_tokens=2048,
            )
        else:
            return ChatOllama(
                base_url=self._base_url,
                model=model_override,
                temperature=0.7,
                num_predict=2048,
            )

    def get_model_info(self) -> dict[str, Any]:
        """Return current model configuration info."""
        return {
            "provider": self._provider,
            "base_url": self._base_url,
            "model": self._model,
            "configured": self._configured,
        }


# ── Module-level singleton helpers ────────────────────────────────────────────

_llm_service: LLMService | None = None


def get_llm_service() -> LLMService:
    """Return (or create) the global LLMService singleton."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service
