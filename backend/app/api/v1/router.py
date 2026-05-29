from fastapi import APIRouter

from app.api.v1.ai_keys import router as ai_keys_router
from app.api.v1.analysis import router as analysis_router
from app.api.v1.articles import router as articles_router
from app.api.v1.jobs import router as jobs_router

api_router = APIRouter()

api_router.include_router(articles_router, prefix="/articles", tags=["articles"])
api_router.include_router(jobs_router, prefix="/jobs", tags=["jobs"])
api_router.include_router(ai_keys_router, prefix="/ai-keys", tags=["ai-keys"])
api_router.include_router(analysis_router, prefix="/analysis", tags=["analysis"])
