import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import DEFAULT_DB_PATH, init_db
from app.providers import provider_from_env
from app.routes import router


def create_app(db_path=None, provider=None, agent=None):
    path = str(db_path or os.environ.get("ISSUE_TRACKER_DB", DEFAULT_DB_PATH))

    @asynccontextmanager
    async def lifespan(app):
        init_db(path)
        yield

    app = FastAPI(title="Mini Issue Tracker", lifespan=lifespan)
    app.state.db_path = path
    # Без параметра провайдер береться з TRIAGE_PROVIDER (типово disabled).
    app.state.provider = provider if provider is not None else provider_from_env()
    # Агентний режим: параметр agent або змінна TRIAGE_AGENT=1.
    app.state.agent = (
        os.environ.get("TRIAGE_AGENT") == "1" if agent is None else agent
    )
    app.include_router(router)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()