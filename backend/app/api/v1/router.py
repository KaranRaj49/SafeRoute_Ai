"""API v1 router aggregating domain endpoints."""

from fastapi import APIRouter

from app.api.v1 import health
from app.api.v1.knowledge import v1_knowledge_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(v1_knowledge_router)

