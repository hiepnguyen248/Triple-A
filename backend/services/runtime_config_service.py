"""Persist and apply administrator-managed runtime configuration."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

from config import get_settings

logger = logging.getLogger(__name__)

CONFIG_FILE = Path(__file__).resolve().parents[1] / "data" / "local_db" / "runtime_settings.json"
PUBLIC_FIELDS = (
    "llm_provider",
    "ollama_base_url",
    "ollama_model",
    "ollama_embedding_model",
    "exacode_base_url",
    "exacode_model",
    "exa_code_base_url",
    "codebeamer_base_url",
    "codebeamer_username",
    "jenkins_base_url",
    "jenkins_username",
)
SECRET_FIELDS = (
    "exacode_api_key",
    "exa_api_key",
    "codebeamer_password",
    "jenkins_api_token",
)


class RuntimeConfigService:
    def load(self) -> Dict[str, Any]:
        if not CONFIG_FILE.exists():
            return {}
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.error("Failed to load runtime settings: %s", exc)
            return {}

    def apply_saved(self) -> None:
        self._apply(self.load(), reconfigure=False)

    def get_public(self) -> Dict[str, Any]:
        settings = get_settings()
        result = {field: getattr(settings, field) for field in PUBLIC_FIELDS}
        result["exacode_api_key_configured"] = bool(settings.exacode_api_key)
        result["exa_api_key_configured"] = bool(settings.exa_api_key)
        result["codebeamer_password_configured"] = bool(settings.codebeamer_password)
        result["jenkins_api_token_configured"] = bool(settings.jenkins_api_token)
        return result

    def update(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        current = self.load()
        for field in (*PUBLIC_FIELDS, *SECRET_FIELDS):
            if field in updates and updates[field] is not None:
                value = str(updates[field]).strip()
                if field.endswith("base_url"):
                    self._validate_url(field, value)
                    value = value.rstrip("/")
                current[field] = value

        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(current, indent=2), encoding="utf-8")
        self._apply(current, reconfigure=True)
        return self.get_public()

    def _apply(self, values: Dict[str, Any], *, reconfigure: bool) -> None:
        settings = get_settings()
        for field in (*PUBLIC_FIELDS, *SECRET_FIELDS):
            if field in values:
                setattr(settings, field, values[field])

        # Auto-connect integrations if configured
        from services.codebeamer_service import get_codebeamer_service
        from services.jenkins_service import get_jenkins_service

        if settings.codebeamer_base_url and settings.codebeamer_username and settings.codebeamer_password:
            try:
                get_codebeamer_service().connect(
                    settings.codebeamer_base_url,
                    settings.codebeamer_username,
                    settings.codebeamer_password,
                )
            except Exception as exc:
                logger.error("Auto-connect Codebeamer failed: %s", exc)

        if settings.jenkins_base_url and settings.jenkins_username and settings.jenkins_api_token:
            try:
                get_jenkins_service().connect(
                    settings.jenkins_base_url,
                    settings.jenkins_username,
                    settings.jenkins_api_token,
                )
            except Exception as exc:
                logger.error("Auto-connect Jenkins failed: %s", exc)

        if not reconfigure:
            return

        from services.llm_service import get_llm_service
        from services.rag_service import configure_rag

        if settings.llm_provider == "exacode":
            get_llm_service().configure(
                provider=settings.llm_provider,
                base_url=settings.exacode_base_url,
                model=settings.exacode_model,
                api_key=settings.exacode_api_key,
            )
        else:
            get_llm_service().configure(
                provider=settings.llm_provider,
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
            )

        configure_rag(
            persist_dir=settings.rag_persist_dir,
            ollama_base_url=settings.ollama_base_url,
            embedding_model=settings.ollama_embedding_model,
        )

    @staticmethod
    def _validate_url(field: str, value: str) -> None:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"{field} must be a valid HTTP or HTTPS URL")


_runtime_config_service: RuntimeConfigService | None = None


def get_runtime_config_service() -> RuntimeConfigService:
    global _runtime_config_service
    if _runtime_config_service is None:
        _runtime_config_service = RuntimeConfigService()
    return _runtime_config_service
