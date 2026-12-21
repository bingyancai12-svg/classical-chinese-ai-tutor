"""REST API endpoints for literary character learning system."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import Settings
from app.models.api import (
    ActAdvanceRequest,
    CharacterChatRequest,
    CharacterChatResponse,
    LLMAuditLogOut,
    LLMRuntimeConfigOut,
    LLMRuntimeUpdateRequest,
    OllamaModelsOut,
    ProfileCreate,
    ProfileModeUpdate,
    ProfileOut,
    ProgressStateOut,
    QuizSubmissionRequest,
    QuizSubmissionResponse,
    SummaryReportOut,
    ThemeDetailOut,
    ThemeSummary,
    TutorChatRequest,
    TutorChatResponse,
    VisibleKnowledgeGraphOut,
)
from app.services.llm_client import build_llm_provider
from app.services.orchestrator import OrchestratorService
from app.services.storage import StorageService
from app.services.theme_loader import ThemeRegistry


router = APIRouter(prefix="/api", tags=["literary-ai"])


def get_registry(request: Request) -> ThemeRegistry:
    return request.app.state.registry


def get_storage(request: Request) -> StorageService:
    return request.app.state.storage


def get_orchestrator(request: Request) -> OrchestratorService:
    return request.app.state.orchestrator


def _serialize_llm_settings(settings: Settings) -> LLMRuntimeConfigOut:
    return LLMRuntimeConfigOut(
        llm_profile=settings.llm_profile,
        llm_mode=settings.llm_mode,  # type: ignore[arg-type]
        active_base_url=settings.active_base_url,
        active_model=settings.active_model,
        ollama_base_url=settings.ollama_base_url,
        ollama_model=settings.ollama_model,
        uedu_base_url=settings.uedu_base_url,
        uedu_model=settings.uedu_model,
        has_uedu_api_key=settings.has_uedu_api_key,
        uedu_key_source=settings.uedu_key_source,
    )


@router.get("/health")
def health(request: Request) -> dict:
    cfg: Settings = request.app.state.settings
    return {
        "status": "ok",
        "llm_mode": cfg.llm_mode,
        "llm_profile": cfg.llm_profile,
        "active_model": cfg.active_model,
        "themes_loaded": len(request.app.state.registry.list_themes()),
    }


@router.get("/settings/llm", response_model=LLMRuntimeConfigOut)
def get_llm_settings(request: Request) -> LLMRuntimeConfigOut:
    return _serialize_llm_settings(request.app.state.settings)


@router.put("/settings/llm", response_model=LLMRuntimeConfigOut)
def update_llm_settings(
    body: LLMRuntimeUpdateRequest,
    request: Request,
) -> LLMRuntimeConfigOut:
    current: Settings = request.app.state.settings
    try:
        updated = current.with_runtime_llm(
            llm_profile=body.llm_profile,
            ollama_base_url=body.ollama_base_url,
            ollama_model=body.ollama_model,
            uedu_base_url=body.uedu_base_url,
            uedu_model=body.uedu_model,
            uedu_api_key=body.uedu_api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    request.app.state.settings = updated
    request.app.state.orchestrator.llm = build_llm_provider(updated)
    return _serialize_llm_settings(updated)


@router.get("/settings/ollama/models", response_model=OllamaModelsOut)
async def discover_ollama_models(
    request: Request,
    base_url: str | None = None,
) -> OllamaModelsOut:
    cfg: Settings = request.app.state.settings
    target_base = (base_url or cfg.ollama_base_url).strip().rstrip("/")
    parsed = urlparse(target_base)
    configured_host = urlparse(cfg.ollama_base_url).hostname
    allowed_hosts = {"127.0.0.1", "localhost", "::1"}
    if configured_host:
        allowed_hosts.add(configured_host)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in allowed_hosts:
        return OllamaModelsOut(
            reachable=False,
            base_url=target_base,
            models=[],
            error="僅允許偵測本機（localhost / 127.0.0.1）或設定中的 Ollama 位址。",
        )

    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(f"{target_base}/models")
            resp.raise_for_status()
            payload = resp.json()
        models = [
            str(item["id"])
            for item in payload.get("data", [])
            if isinstance(item, dict) and item.get("id")
        ]
        return OllamaModelsOut(reachable=True, base_url=target_base, models=models)
    except Exception as exc:
        return OllamaModelsOut(
            reachable=False,
            base_url=target_base,
            models=[],
            error=f"無法連線本機 Ollama（{exc}），請確認桌面 Ollama 服務已啟動。",
        )


@router.get("/themes", response_model=list[ThemeSummary])
def list_themes(registry: ThemeRegistry = Depends(get_registry)) -> list[ThemeSummary]:
    return [
        ThemeSummary(
            theme_id=t.theme_id,
            title=t.title,
            source_work=t.source_work,
            author=t.author,
            era=t.era,
            summary=t.summary,
            act_count=len(t.acts),
            character_count=len(t.characters),
            has_knowledge_graph=bool(t.knowledge_graph and t.knowledge_graph.relations),
        )
        for t in registry.list_themes()
    ]


@router.post("/themes/reload")
def reload_themes(registry: ThemeRegistry = Depends(get_registry)) -> dict:
    registry.reload()
    return {"reloaded": True, "count": len(registry.list_themes())}


@router.get("/themes/{theme_id}", response_model=ThemeDetailOut)
def get_theme_detail(
    theme_id: str,
    registry: ThemeRegistry = Depends(get_registry),
) -> ThemeDetailOut:
    try:
        theme = registry.get_theme(theme_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    graphs_by_act: dict[int, VisibleKnowledgeGraphOut] = {}
    for act in theme.acts:
        edges = registry.visible_relations_for_stage(theme, act.act_number)
        graphs_by_act[act.act_number] = VisibleKnowledgeGraphOut(
            act_number=act.act_number,
            nodes=theme.characters,
            edges=edges,
        )
    return ThemeDetailOut(theme=theme, visible_graphs_by_act=graphs_by_act)


@router.get("/profiles", response_model=list[ProfileOut])
def list_profiles(storage: StorageService = Depends(get_storage)) -> list[ProfileOut]:
    return storage.list_profiles()


@router.post("/profiles", response_model=ProfileOut)
def create_profile(
    body: ProfileCreate,
    storage: StorageService = Depends(get_storage),
) -> ProfileOut:
    return storage.create_profile(body.nickname)


@router.patch("/profiles/{profile_id}/mode", response_model=ProfileOut)
def update_profile_mode(
    profile_id: str,
    body: ProfileModeUpdate,
    storage: StorageService = Depends(get_storage),
) -> ProfileOut:
    try:
        return storage.update_study_mode(profile_id, body.study_mode)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/profiles/{profile_id}/reset")
def reset_profile(
    profile_id: str,
    theme_id: str | None = None,
    storage: StorageService = Depends(get_storage),
) -> dict:
    try:
        storage.reset_profile(profile_id, theme_id=theme_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"reset": True, "profile_id": profile_id, "theme_id": theme_id}


@router.get("/progress/{profile_id}/{theme_id}", response_model=ProgressStateOut)
def get_progress(
    profile_id: str,
    theme_id: str,
    registry: ThemeRegistry = Depends(get_registry),
    storage: StorageService = Depends(get_storage),
) -> ProgressStateOut:
    try:
        registry.get_theme(theme_id)
        return storage.get_or_init_progress(profile_id, theme_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/chat/history/{profile_id}/{theme_id}")
def get_chat_history(
    profile_id: str,
    theme_id: str,
    channel: str | None = None,
    character_id: str | None = None,
    storage: StorageService = Depends(get_storage),
) -> list[dict]:
    try:
        storage.get_profile(profile_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return storage.list_chat_messages(
        profile_id=profile_id,
        theme_id=theme_id,
        channel=channel,
        character_id=character_id,
    )


@router.post("/chat/character", response_model=CharacterChatResponse)
async def chat_character(
    body: CharacterChatRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> CharacterChatResponse:
    try:
        return await orchestrator.chat_with_character(
            profile_id=body.profile_id,
            theme_id=body.theme_id,
            act_number=body.act_number,
            character_id=body.character_id,
            message=body.message,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/chat/tutor", response_model=TutorChatResponse)
async def chat_tutor(
    body: TutorChatRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> TutorChatResponse:
    try:
        return await orchestrator.chat_with_tutor(
            profile_id=body.profile_id,
            theme_id=body.theme_id,
            act_number=body.act_number,
            question=body.question,
            quiz_id=body.quiz_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/quiz/submit", response_model=QuizSubmissionResponse)
def submit_quiz(
    body: QuizSubmissionRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> QuizSubmissionResponse:
    try:
        return orchestrator.submit_quiz(
            profile_id=body.profile_id,
            theme_id=body.theme_id,
            quiz_id=body.quiz_id,
            selected_option_ids=body.selected_option_ids,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/acts/advance", response_model=ProgressStateOut)
def advance_act(
    body: ActAdvanceRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> ProgressStateOut:
    try:
        return orchestrator.advance_act(
            profile_id=body.profile_id,
            theme_id=body.theme_id,
            target_act=body.target_act,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/summary/{profile_id}/{theme_id}", response_model=SummaryReportOut)
def get_summary_report(
    profile_id: str,
    theme_id: str,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> SummaryReportOut:
    try:
        return orchestrator.build_summary_report(profile_id, theme_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/teacher/logs", response_model=list[LLMAuditLogOut])
def get_teacher_llm_logs(
    profile_id: str | None = None,
    theme_id: str | None = None,
    limit: int = 50,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> list[LLMAuditLogOut]:
    """Teacher/evaluator-only endpoint exposing prompts, raw/cleaned replies, and guardrail triggers."""
    return orchestrator.list_llm_audit_logs(
        profile_id=profile_id,
        theme_id=theme_id,
        limit=limit,
    )
