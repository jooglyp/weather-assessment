from __future__ import annotations

from fastapi import FastAPI

from wx_service.api.routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="wx-service", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app
