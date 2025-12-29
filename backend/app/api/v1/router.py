"""API v1 router - aggregates all endpoint routers."""

from fastapi import APIRouter

from app.api.v1 import books, chat, health, hierarchy, jobs, search

api_router = APIRouter()

# Include all routers
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(books.router, prefix="/books", tags=["Books"])
api_router.include_router(hierarchy.router, tags=["Hierarchy"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["Jobs"])
api_router.include_router(search.router, prefix="/search", tags=["Search"])
api_router.include_router(chat.router, prefix="/chat", tags=["Chat"])
