from fastapi import FastAPI

from app.routes.health import router as health_router
from app.routes.requirements import router as requirements_router

app = FastAPI(title="QA Documind API")
app.include_router(health_router)
app.include_router(requirements_router)

