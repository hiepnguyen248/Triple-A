"""
routes/__init__.py — Export all API routers.
"""

from routes.auth import router as auth_router
from routes.admin import router as admin_router
from routes.chat import router as chat_router
from routes.codebeamer import router as codebeamer_router
from routes.generator import router as generator_router
from routes.jenkins import router as jenkins_router
from routes.knowledge import router as knowledge_router

__all__ = [
    "auth_router",
    "admin_router",
    "chat_router",
    "codebeamer_router",
    "generator_router",
    "jenkins_router",
    "knowledge_router",
]
