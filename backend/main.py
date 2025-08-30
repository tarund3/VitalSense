from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import users, workouts, sleep, feedback
from .deps import get_coach

ALLOWED_ORIGINS = ["http://localhost:3000", "http://localhost:8501"]


def create_app() -> FastAPI:
    app = FastAPI(title="VitalSense API", version="1.0.0")

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Healthcheck
    @app.get("/healthz", tags=["health"])
    def healthcheck():
        return {"status": "ok"}

    # API v1
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(workouts.router, prefix="/api/v1")
    app.include_router(sleep.router, prefix="/api/v1")
    app.include_router(feedback.router, prefix="/api/v1")

    _ = get_coach()

    return app


app = create_app()
