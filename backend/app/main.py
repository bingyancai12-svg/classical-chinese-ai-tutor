"""FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.routers.api import router as api_router
from app.services.llm_client import LLMProvider, MockLLMProvider, OpenAIUeduProvider
from app.services.orchestrator import OrchestratorService
from app.services.storage import StorageService
from app.services.theme_loader import ThemeRegistry


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_mode == "live":
        return OpenAIUeduProvider(
            base_url=settings.uedu_base_url,
            api_key=settings.uedu_api_key,
            model=settings.uedu_model,
        )
    return MockLLMProvider()


def create_app(
    settings: Settings | None = None,
    llm_override: LLMProvider | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(
        title="AI 文學角色互動學習系統",
        description="原典錨定 × 認知隔離 Multi-Agent × 高中學測國文素養互動平台",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    registry = ThemeRegistry(
        themes_dir=cfg.themes_dir,
        context_segment_limit=cfg.context_segment_limit,
    )
    storage = StorageService(db_path=cfg.db_path)
    llm = llm_override or build_llm_provider(cfg)
    orchestrator = OrchestratorService(registry=registry, storage=storage, llm=llm)

    app.state.settings = cfg
    app.state.registry = registry
    app.state.storage = storage
    app.state.orchestrator = orchestrator

    app.include_router(api_router)
    return app


app = create_app()
