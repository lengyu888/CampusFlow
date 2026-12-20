from __future__ import annotations

import asyncio
import json
import sqlite3
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from datetime import date as Date
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from openai import APIConnectionError, APIStatusError, BadRequestError
from openai import AuthenticationError as OpenAIAuthenticationError
from openai import RateLimitError as OpenAIRateLimitError

from .accounts import (
    AccountConflictError,
    AccountStore,
    UserRecord,
)
from .accounts import (
    AuthenticationError as AccountAuthenticationError,
)
from .action_service import ActionError, ActionService
from .agent import AgentBudgetExceeded, AgentConfigurationError, AgentService
from .baidu_maps import CAMPUS_QUERY, CITY, BaiduMapsError
from .campus_data_status import (
    ISSUE_MESSAGES,
    LEGACY_ISSUES,
    campus_data_issue,
    campus_data_status,
    campus_status_evidence,
    stored_campus_issue,
)
from .campus_services import (
    building_name,
    classroom_items,
    classroom_usage_items,
    electricity_overview,
)
from .config import Settings, get_settings
from .countdowns import register_countdowns
from .evidence import campus_supported
from .experience_api import register_experiences
from .experience_service import ExperienceService
from .focus_schemas import (
    FocusActive,
    FocusDetail,
    FocusList,
    FocusOperation,
    FocusRequest,
    FocusUUID,
)
from .focus_service import FocusError, FocusService
from .hduhelp import RESOURCE_REQUESTS, HDUHelpError, HDUHelpService, SyncResult, TokenSet
from .hduhelp_access import HDUHelpAccess
from .hduhelp_presenter import build_hduhelp_presentation
from .hduhelp_refresh import RefreshCoordinator
from .key_vault import ApiKeyVault
from .knowledge import (
    KnowledgeCatalogResponse,
    KnowledgeHit,
    KnowledgeSearchResponse,
    KnowledgeService,
)
from .learning_preferences import register_learning_preferences
from .memory_api import register_memories
from .memory_extractor import LangMemExtractor
from .memory_receipts import MemoryTurnReceipt
from .memory_service import MemoryService
from .memory_store import MemoryStore
from .memory_tools import CURRENT_MEMORY_TURN, MemoryTurn
from .model_catalog import ModelCatalog
from .replanning import ReplanError, ReplanningService
from .review_schemas import ReviewSnapshot
from .review_service import ReviewError, ReviewService
from .run_service import RunError, RunService
from .schedule_subscription import (
    ScheduleSubscriptionError,
    ScheduleSubscriptionService,
    require_complete_subscription,
)
from .schemas import (
    ActionConfirmRequest,
    ActionTaskRequest,
    AdminUserSummary,
    AgentRunRequest,
    AuthResponse,
    BaiduMapKeyStatus,
    BaiduMapSettingsStatus,
    BaiduMapSettingsUpdate,
    CampusCorrection,
    CampusCorrectionCreate,
    CampusDataIssue,
    CampusDataPlace,
    CampusDataSnapshot,
    CampusMapParseResult,
    CampusNotice,
    CampusPlaceCandidates,
    CampusPlaceSelection,
    CampusPlaceSelectionRequest,
    CampusRoute,
    ChatRequest,
    ChatResponse,
    ClassroomSearchResponse,
    ClassroomUsageResponse,
    ConfirmActionResponse,
    CoursePermissionRequest,
    ElectricityOverview,
    HDUHelpConnectionStatus,
    HDUHelpConnectResponse,
    HDUHelpDataResponse,
    HDUHelpPatConnectRequest,
    HDUHelpResourceSnapshot,
    HDUHelpSyncResponse,
    HealthResponse,
    HistoryMessage,
    ImageParseRequest,
    LoginRequest,
    ModelCatalogResponse,
    OnboardingRequest,
    OnboardingResponse,
    OnboardingSaveReceipt,
    OnboardingSnapshot,
    PendingAction,
    PlanningActionRequest,
    PlanningConflictsResponse,
    PlanningOverview,
    PlanningTask,
    RegisterRequest,
    ReplanPreview,
    RunEventsPage,
    RunSnapshot,
    ScheduleSubscriptionPreview,
    ScheduleSubscriptionRequest,
    ScheduleSubscriptionStatus,
    ScheduleSubscriptionSyncResponse,
    SessionContext,
    SessionRenameRequest,
    SessionSummary,
    SkillAuditEntry,
    SkillInstallRequest,
    SkillStateUpdate,
    SkillSummary,
    TaskCreateRequest,
    TaskStatusCancelRequest,
    TaskStatusConfirmRequest,
    TaskStatusOperation,
    TaskStatusRequest,
    TaskStatusUpdate,
    TimetableParseResult,
    TimetableSaveReceipt,
    TimetableSaveRequest,
    TimetableSnapshot,
    UserContextResponse,
    UserProfile,
    UserSettingsUpdate,
    WeatherForecast,
)
from .session_service import SessionError
from .skills import SkillStore
from .store import CampusStore
from .timetable_service import TimetableError, TimetableService
from .tool_presentation import present_tool_trace
from .vision import ImageValidationError, VisionService
from .weather import WeatherService

SESSION_COOKIE = "campusflow_session"


class CampusFlowError(HTTPException):
    """Stable error codes while preserving the existing string detail field."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        code: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code


def _request_token(request: Request) -> str | None:
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return request.cookies.get(SESSION_COOKIE)


async def _require_user(request: Request) -> UserRecord:
    token = _request_token(request)
    account_store: AccountStore = request.app.state.account_store
    user = account_store.resolve_session(token) if token else None
    if user is None:
        raise CampusFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录 CampusFlow。",
            code="LOGIN_REQUIRED",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[UserRecord, Depends(_require_user)]


def _user_profile(user: UserRecord) -> UserProfile:
    return UserProfile(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
        school=user.school,
        campus=user.campus,
        semester=user.semester,
        onboarding_complete=user.onboarding_complete,
        role=user.role,
        api_key_configured=user.api_key_configured,
        api_key_hint=user.api_key_hint,
    )


def _deepseek_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, OpenAIAuthenticationError):
        return CampusFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="所选模型的凭据无效、已失效或没有访问权限。",
            code="MODEL_AUTH_INVALID",
        )
    if isinstance(exc, OpenAIRateLimitError):
        return CampusFlowError(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="模型请求过于频繁或供应商额度不足，请稍后重试或联系服务维护者。",
            code="MODEL_RATE_LIMITED",
        )
    if isinstance(exc, BadRequestError):
        return CampusFlowError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="模型服务拒绝了请求，请检查模型配置或输入内容。",
            code="MODEL_REQUEST_REJECTED",
        )
    if isinstance(exc, APIConnectionError):
        return CampusFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="暂时无法连接模型服务，请稍后重试或联系服务维护者。",
            code="MODEL_UNAVAILABLE",
        )
    if isinstance(exc, APIStatusError):
        return CampusFlowError(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="模型服务暂时不可用，请稍后重试。",
            code="MODEL_UNAVAILABLE",
        )
    return CampusFlowError(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="本次模型请求未完成，请核对配置后重试。",
        code="MODEL_UNAVAILABLE",
    )


def create_app(
    *,
    settings: Settings | None = None,
    store: CampusStore | None = None,
    agent_service: AgentService | None = None,
    account_store: AccountStore | None = None,
    vision_service: VisionService | None = None,
    api_key_vault: ApiKeyVault | None = None,
    skill_store: SkillStore | None = None,
    schedule_subscription_service: ScheduleSubscriptionService | None = None,
    hduhelp_service: HDUHelpService | None = None,
    hduhelp_access: HDUHelpAccess | None = None,
    replanning_service: ReplanningService | None = None,
    timetable_service: TimetableService | None = None,
    action_service: ActionService | None = None,
    weather_service: WeatherService | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    model_catalog = ModelCatalog(settings)
    store = store or CampusStore(settings.database_path)
    store.configure_baidu_maps(settings)
    account_store = account_store or AccountStore(settings.database_path)
    replanning_service = replanning_service or ReplanningService(account_store, store)
    timetable_service = timetable_service or TimetableService(account_store, store)
    action_service = action_service or ActionService(account_store, store)
    task_status_service = action_service.task_status_service()
    focus_service = FocusService(action_service)
    review_service = ReviewService(focus_service, task_status_service)
    skill_store = skill_store or SkillStore(settings.database_path)
    api_key_vault = api_key_vault or ApiKeyVault(settings)

    def decrypt_map_key(entry: tuple[str, str] | None) -> str | None:
        if entry is None:
            return None
        try:
            return api_key_vault.decrypt(entry[0])
        except ValueError:
            raise BaiduMapsError(
                "MAP_NOT_CONFIGURED",
                message="当前账号的地图密钥无法读取，请在个人设置中重新配置。",
            ) from None

    def personal_baidu_server_key(user_id: str) -> str | None:
        return decrypt_map_key(account_store.get_baidu_map_credentials(user_id).get("server"))

    store.set_baidu_server_key_lookup(personal_baidu_server_key)
    hduhelp_service = hduhelp_service or HDUHelpService(settings)
    hduhelp_access = hduhelp_access or HDUHelpAccess(
        account_store,
        api_key_vault,
        hduhelp_service,
    )
    weather_service = weather_service or WeatherService(settings)
    knowledge_service = KnowledgeService()
    agent_service = agent_service or AgentService(
        settings,
        store,
        skill_store,
        account_store,
        api_key_vault,
        hduhelp_access,
        weather_service=weather_service,
    )
    campus_refresh = getattr(agent_service, "campus_refresh", None) or RefreshCoordinator(
        settings, account_store, api_key_vault, hduhelp_access
    )
    vision_service = vision_service or VisionService(settings)
    schedule_subscription_service = schedule_subscription_service or ScheduleSubscriptionService()

    run_service = RunService(store, agent_service, settings)
    memory_store = MemoryStore(run_service.connection, store._lock)

    def memory_credential(user_id: str, _model: str) -> str:
        encrypted = account_store.get_api_key_encrypted(user_id)
        if not encrypted:
            raise AgentConfigurationError("请先在用户设置中配置模型凭据。", "MODEL_KEY_REQUIRED")
        return api_key_vault.decrypt(encrypted)

    memory_service = MemoryService(
        memory_store, settings, LangMemExtractor(settings, memory_credential),
    )
    experience_service = ExperienceService(
        memory_store, focus_service, feature_enabled=settings.agent_memory_enabled,
    )
    memory_service.experiences = experience_service
    run_service.memory_service = memory_service
    if isinstance(agent_service, AgentService):
        agent_service.long_term_memory = memory_service

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        memory_service.start()
        try:
            yield
        finally:
            await run_service.shutdown()
            await memory_service.shutdown()
            if isinstance(hduhelp_service, HDUHelpService):
                await hduhelp_service.aclose()

    app = FastAPI(
        title="CampusFlow Agent API",
        version="0.9.0",
        description="带校园路线图、版本化数据、课表订阅、规划执行与 Skills 的大学规划 Agent",
        lifespan=lifespan,
    )
    app.state.run_service = run_service
    app.state.memory_service = memory_service
    app.state.experience_service = experience_service

    @app.exception_handler(BaiduMapsError)
    async def baidu_maps_error_handler(request: Request, exc: BaiduMapsError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code,
                            content={"detail": exc.message, "code": exc.code},
                            headers={"Cache-Control": "no-store"})

    def map_renderer_config(
        browser_ak: str, server_ak: str, route_configured: bool,
    ) -> JSONResponse:
        if browser_ak in (server_ak, (settings.baidu_map_server_ak or "").strip()):
            browser_ak = ""
        return JSONResponse(content={
            "browser_ak": browser_ak, "configured": bool(browser_ak),
            "route_configured": route_configured,
            "campus_query": CAMPUS_QUERY, "city": CITY,
        }, headers={"Cache-Control": "no-store"})

    @app.get("/api/v1/maps/baidu/config")
    async def baidu_maps_config() -> JSONResponse:
        return map_renderer_config(
            default_baidu_browser_key(),
            (settings.baidu_map_server_ak or "").strip(),
            store._baidu_maps.configured,
        )

    @app.exception_handler(ReviewError)
    async def review_error_handler(request: Request, exc: ReviewError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    @app.exception_handler(FocusError)
    async def focus_error_handler(request: Request, exc: FocusError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    @app.exception_handler(RequestValidationError)
    async def request_error_handler(request: Request, exc: RequestValidationError):
        if request.url.path.startswith("/api/v1/experiences"):
            return JSONResponse(
                status_code=422,
                content={"code": "EXPERIENCE_INVALID",
                         "detail": "规划经验参数无效，请刷新后重试。"},
                headers={"Cache-Control": "no-store"},
            )
        if request.url.path.endswith("/api/v1/me/baidu-maps"):
            return JSONResponse(
                status_code=422,
                content={"detail": "百度地图 AK 格式无效，请检查输入后重试。",
                         "code": "BAIDU_MAP_SETTINGS_INVALID"},
                headers={"Cache-Control": "no-store"},
            )
        if request.url.path == "/api/v1/reviews":
            return JSONResponse(
                status_code=422,
                content={"detail": "回看日期或范围无效，请重新选择。", "code": "REVIEW_INVALID"},
            )
        if request.url.path.startswith(("/api/v1/focus-records", "/api/v1/focus-operations")):
            return JSONResponse(
                status_code=422,
                content={"detail": "专注操作参数无效，未修改记录。", "code": "FOCUS_INVALID"},
            )
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(RunError)
    async def run_error_handler(request: Request, exc: RunError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    @app.exception_handler(SessionError)
    async def session_error_handler(request: Request, exc: SessionError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    @app.exception_handler(CampusFlowError)
    async def campusflow_error_handler(request: Request, exc: CampusFlowError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
            headers=exc.headers,
        )

    @app.exception_handler(AgentConfigurationError)
    async def model_configuration_handler(
        request: Request, exc: AgentConfigurationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    @app.exception_handler(ReplanError)
    async def replan_error_handler(request: Request, exc: ReplanError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
        )

    @app.exception_handler(TimetableError)
    async def timetable_error_handler(request: Request, exc: TimetableError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    @app.exception_handler(ActionError)
    async def action_error_handler(request: Request, exc: ActionError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code}
        )

    app.state.action_service = action_service
    app.state.task_status_service = task_status_service
    app.state.focus_service = focus_service
    app.state.review_service = review_service
    app.state.replanning_service = replanning_service
    app.state.timetable_service = timetable_service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )
    app.state.settings = settings
    app.state.store = store
    app.state.account_store = account_store
    app.state.model_catalog = model_catalog
    register_learning_preferences(app, account_store, _require_user)
    register_countdowns(app, account_store, _require_user)
    memory_service.preferences = app.state.learning_preferences
    register_memories(app, memory_store, _require_user, memory_service)
    register_experiences(app, experience_service, _require_user)
    app.state.agent_service = agent_service
    app.state.vision_service = vision_service
    app.state.api_key_vault = api_key_vault
    app.state.skill_store = skill_store
    app.state.schedule_subscription_service = schedule_subscription_service
    app.state.weather_service = weather_service
    app.state.knowledge_service = knowledge_service
    app.state.hduhelp_service = hduhelp_service
    app.state.hduhelp_access = hduhelp_access

    web_dir = Path(__file__).parent / "web"
    app.mount("/static", StaticFiles(directory=web_dir), name="static")

    def issue_session(user: UserRecord, response: Response) -> AuthResponse:
        token = account_store.create_session(user.user_id)
        response.set_cookie(
            key=SESSION_COOKIE,
            value=token,
            max_age=30 * 24 * 60 * 60,
            httponly=True,
            secure=settings.app_env == "production",
            samesite="lax",
            path="/",
        )
        return AuthResponse(user=_user_profile(user), access_token=token)

    def load_user_context(user: UserRecord) -> None:
        timetable, campus_map = account_store.get_context(user.user_id)
        store.set_user_context(
            user.user_id,
            timetable=timetable,
            campus_map=campus_map,
        )

    def load_api_key(user: UserRecord) -> str:
        encrypted = account_store.get_api_key_encrypted(user.user_id)
        if not encrypted:
            raise CampusFlowError(
                status_code=status.HTTP_409_CONFLICT,
                detail="请先在用户设置中配置 DeepSeek API Key。",
                code="MODEL_KEY_REQUIRED",
            )
        try:
            return api_key_vault.decrypt(encrypted)
        except ValueError as exc:
            raise CampusFlowError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="账户模型凭据暂时无法读取，请重新配置或联系服务维护者。",
                code="MODEL_KEY_REQUIRED",
            ) from exc

    def selected_model_key(user: UserRecord, model_id: str) -> str:
        route = model_catalog.require_capabilities(model_id)
        # Never decrypt a user's DeepSeek credential for an additional provider, even as fallback.
        account_key = load_api_key(user) if route.uses_account_key else ""
        return model_catalog.credentials(model_id, account_key)[1]

    @app.get("/api/v1/models", response_model=ModelCatalogResponse)
    async def available_models(user: CurrentUser) -> ModelCatalogResponse:
        return model_catalog.public_catalog(user.api_key_configured)

    @app.get("/api/v1/knowledge/search", response_model=KnowledgeSearchResponse)
    async def search_knowledge(
        user: CurrentUser, q: Annotated[str, Query(min_length=1, max_length=200)]
    ) -> KnowledgeSearchResponse:
        return knowledge_service.search(q, user.school, user.campus)

    @app.get("/api/v1/knowledge/catalog", response_model=KnowledgeCatalogResponse)
    async def knowledge_catalog(user: CurrentUser) -> KnowledgeCatalogResponse:
        return knowledge_service.catalog(user.school, user.campus)

    @app.get("/api/v1/knowledge/sources/{source_id}", response_model=KnowledgeHit)
    async def knowledge_source(source_id: str, user: CurrentUser) -> KnowledgeHit:
        source = knowledge_service.source(source_id, user.school, user.campus)
        if source is None:
            raise CampusFlowError(
                404, "此参考来源不存在或不适用于当前校区。", "KNOWLEDGE_SOURCE_NOT_FOUND"
            )
        return source

    def subscription_status(user_id: str) -> ScheduleSubscriptionStatus:
        saved = account_store.get_schedule_subscription(user_id)
        if not saved:
            return ScheduleSubscriptionStatus()
        return ScheduleSubscriptionStatus(configured=True, **saved)

    def hduhelp_status(user_id: str) -> HDUHelpConnectionStatus:
        connection = HDUHelpConnectionStatus(**account_store.get_hduhelp_status(user_id))
        if connection.connection_state == "auth_invalid":
            connection.last_error = ISSUE_MESSAGES["auth_invalid"]
        elif connection.last_error:
            connection.last_error = "部分校园资料更新失败，请查看各项状态。"
        return connection

    def save_hduhelp_tokens(
        user_id: str,
        tokens: TokenSet,
        *,
        identity: dict | None = None,
        update: bool = False,
    ) -> None:
        access_encrypted = api_key_vault.encrypt(tokens.access_token)
        refresh_encrypted = (
            api_key_vault.encrypt(tokens.refresh_token) if tokens.refresh_token else None
        )
        if update:
            account_store.update_hduhelp_tokens(
                user_id=user_id,
                access_token_encrypted=access_encrypted,
                refresh_token_encrypted=refresh_encrypted,
                token_type=tokens.token_type,
                scopes=tokens.scopes,
                expires_at=tokens.expires_at,
            )
            return
        account_store.save_hduhelp_connection(
            user_id=user_id,
            access_token_encrypted=access_encrypted,
            refresh_token_encrypted=refresh_encrypted,
            token_type=tokens.token_type,
            scopes=tokens.scopes,
            expires_at=tokens.expires_at,
            identity=identity,
            auth_mode="oauth",
        )

    def campus_read_error(issue: CampusDataIssue) -> CampusFlowError:
        return CampusFlowError(502, ISSUE_MESSAGES[issue], f"HDUHELP_{issue.upper()}")

    def prepare_hduhelp_sync(
        result: SyncResult,
    ) -> tuple[dict[str, str], dict[str, str], dict[str, CampusDataIssue]]:
        encrypted, errors, issues = {}, {}, {}
        for name, raw_error in result.errors.items():
            if name in RESOURCE_REQUESTS:
                code = result.error_codes.get(name)
                issue = campus_data_issue(code) if code else stored_campus_issue(None, raw_error)
                issues[name] = issue or "upstream_error"
                errors[name] = (
                    raw_error if raw_error in LEGACY_ISSUES else ISSUE_MESSAGES[issues[name]]
                )
        for name, data in result.resources.items():
            if name not in RESOURCE_REQUESTS:
                continue
            try:
                if not isinstance(data, dict | list):
                    raise ValueError("unsupported resource data")
                encrypted[name] = api_key_vault.encrypt(
                    json.dumps(data, ensure_ascii=False, allow_nan=False)
                )
            except (ValueError, TypeError):
                issues[name] = "upstream_error"
                errors[name] = ISSUE_MESSAGES["upstream_error"]
        return encrypted, errors, issues

    @app.get("/", include_in_schema=False)
    async def frontend() -> FileResponse:
        return FileResponse(web_dir / "index.html")

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            supported_models=list(model_catalog.routes),
        )

    @app.post("/api/v1/auth/register", response_model=AuthResponse, status_code=201)
    async def register(payload: RegisterRequest, response: Response) -> AuthResponse:
        try:
            raw_api_key = (
                payload.api_key.get_secret_value().strip() if payload.api_key is not None else None
            )
            user = account_store.register(
                email=payload.email,
                password=payload.password,
                display_name=payload.display_name,
                api_key_encrypted=(
                    api_key_vault.encrypt(raw_api_key) if raw_api_key is not None else None
                ),
                api_key_hint=f"•••• {raw_api_key[-4:]}" if raw_api_key is not None else None,
            )
        except AccountConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return issue_session(user, response)

    @app.post("/api/v1/auth/login", response_model=AuthResponse)
    async def login(payload: LoginRequest, response: Response) -> AuthResponse:
        try:
            user = account_store.authenticate(email=payload.email, password=payload.password)
        except (AccountAuthenticationError, ValueError) as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        return issue_session(user, response)

    @app.post("/api/v1/auth/logout", status_code=204)
    async def logout(request: Request, response: Response) -> Response:
        token = _request_token(request)
        if token:
            account_store.delete_session(token)
        response.delete_cookie(SESSION_COOKIE, path="/")
        response.status_code = status.HTTP_204_NO_CONTENT
        return response

    @app.get("/api/v1/me", response_model=UserProfile)
    async def me(user: CurrentUser) -> UserProfile:
        return _user_profile(user)

    @app.put("/api/v1/me/settings", response_model=UserProfile)
    async def update_settings(
        payload: UserSettingsUpdate,
        user: CurrentUser,
    ) -> UserProfile:
        encrypted: str | None = None
        hint: str | None = None
        if payload.api_key is not None:
            raw_api_key = payload.api_key.get_secret_value()
            encrypted = api_key_vault.encrypt(raw_api_key)
            hint = f"•••• {raw_api_key[-4:]}"
        try:
            updated = account_store.update_settings(
                user_id=user.user_id,
                display_name=payload.display_name,
                school=payload.school,
                campus=payload.campus,
                semester=payload.semester,
                api_key_encrypted=encrypted,
                api_key_hint=hint,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _user_profile(updated)

    @app.get("/api/v1/me/context", response_model=UserContextResponse)
    async def user_context(user: CurrentUser) -> UserContextResponse:
        timetable, campus_map = account_store.get_context(user.user_id)
        return UserContextResponse(timetable=timetable, campus_map=campus_map)

    def map_key_status(
        entry: tuple[str, str] | None, fallback: str | None,
    ) -> BaiduMapKeyStatus:
        if entry is not None:
            return BaiduMapKeyStatus(configured=True, source="account", hint=entry[1])
        configured = bool((fallback or "").strip())
        return BaiduMapKeyStatus(configured=configured, source="server" if configured else "none")

    def default_baidu_browser_key() -> str:
        browser_ak = (settings.baidu_map_browser_ak or "").strip()
        server_ak = (settings.baidu_map_server_ak or "").strip()
        return browser_ak if browser_ak != server_ak else ""

    def map_settings_status(entries: dict[str, tuple[str, str]]) -> BaiduMapSettingsStatus:
        return BaiduMapSettingsStatus(
            browser=map_key_status(entries.get("browser"), default_baidu_browser_key()),
            server=map_key_status(entries.get("server"), settings.baidu_map_server_ak),
        )

    def effective_map_keys(entries: dict[str, tuple[str, str]]) -> tuple[str, str]:
        browser_ak = decrypt_map_key(entries.get("browser"))
        server_ak = decrypt_map_key(entries.get("server"))
        return (
            default_baidu_browser_key() if browser_ak is None else browser_ak,
            (settings.baidu_map_server_ak or "").strip() if server_ak is None else server_ak,
        )

    def validate_map_keys(entries: dict[str, tuple[str, str]]) -> None:
        browser_ak, server_ak = effective_map_keys(entries)
        if browser_ak and browser_ak in (server_ak, (settings.baidu_map_server_ak or "").strip()):
            raise CampusFlowError(
                status_code=422,
                detail="浏览器端与服务端必须使用不同的百度地图 AK。",
                code="BAIDU_MAP_SETTINGS_INVALID",
                headers={"Cache-Control": "no-store"},
            )

    @app.get("/api/v1/me/baidu-maps", response_model=BaiduMapSettingsStatus)
    async def get_baidu_map_settings(
        user: CurrentUser, response: Response,
    ) -> BaiduMapSettingsStatus:
        response.headers["Cache-Control"] = "no-store"
        return map_settings_status(account_store.get_baidu_map_credentials(user.user_id))

    @app.put("/api/v1/me/baidu-maps", response_model=BaiduMapSettingsStatus)
    async def update_baidu_map_settings(
        payload: BaiduMapSettingsUpdate, user: CurrentUser, response: Response,
    ) -> BaiduMapSettingsStatus:
        response.headers["Cache-Control"] = "no-store"
        changes: dict[str, tuple[str, str] | None] = {}
        for kind, value in (("browser", payload.browser_ak), ("server", payload.server_ak)):
            if f"{kind}_ak" not in payload.model_fields_set:
                continue
            if value is None:
                changes[kind] = None
            else:
                key = value.get_secret_value()
                changes[kind] = (api_key_vault.encrypt(key), f"•••• {key[-4:]}")
        saved = account_store.update_baidu_map_credentials(
            user.user_id, changes, validate=validate_map_keys,
        )
        return map_settings_status(saved)

    @app.get("/api/v1/me/baidu-maps/config")
    async def account_baidu_maps_config(user: CurrentUser) -> JSONResponse:
        entries = account_store.get_baidu_map_credentials(user.user_id)
        browser_ak, server_ak = effective_map_keys(entries)
        return map_renderer_config(
            browser_ak, server_ak, store._baidu_maps.configured_for(server_ak),
        )

    @app.get("/api/v1/me/timetable", response_model=TimetableSnapshot)
    async def timetable_snapshot(user: CurrentUser) -> TimetableSnapshot:
        return timetable_service.snapshot(user.user_id)

    @app.put("/api/v1/me/timetable", response_model=TimetableSaveReceipt)
    async def save_timetable(
        payload: TimetableSaveRequest, user: CurrentUser
    ) -> TimetableSaveReceipt:
        try:
            return timetable_service.save(user.user_id, payload)
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "未能核实课表保存结果，请保留本次操作编号并核对回执。", "TIMETABLE_SAVE_FAILED"
            ) from exc

    @app.get("/api/v1/me/timetable/operations/{operation_id}", response_model=TimetableSaveReceipt)
    async def timetable_receipt(operation_id: UUID, user: CurrentUser) -> TimetableSaveReceipt:
        return timetable_service.receipt(user.user_id, operation_id)

    @app.get("/api/v1/hduhelp/status", response_model=HDUHelpConnectionStatus)
    async def get_hduhelp_status(user: CurrentUser) -> HDUHelpConnectionStatus:
        return hduhelp_status(user.user_id)

    @app.post("/api/v1/hduhelp/connect", response_model=HDUHelpConnectResponse)
    async def connect_hduhelp(user: CurrentUser) -> HDUHelpConnectResponse:
        try:
            start = hduhelp_service.start_authorization()
        except HDUHelpError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        account_store.save_hduhelp_oauth_state(
            user_id=user.user_id,
            state=start.state,
            verifier_encrypted=api_key_vault.encrypt(start.code_verifier),
            expires_at=start.expires_at,
        )
        return HDUHelpConnectResponse(
            authorize_url=start.authorize_url,
            expires_at=start.expires_at,
            scopes=hduhelp_service.scopes,
        )

    @app.put("/api/v1/hduhelp/pat", response_model=HDUHelpSyncResponse)
    async def connect_hduhelp_pat(
        payload: HDUHelpPatConnectRequest,
        user: CurrentUser,
    ) -> HDUHelpSyncResponse:
        pat = payload.pat.get_secret_value().strip()
        if not pat.startswith("hduhelp_pat_"):
            raise HTTPException(
                status_code=422,
                detail="请输入以 hduhelp_pat_ 开头的 HDUHelp 个人访问令牌。",
            )
        result = await hduhelp_service.sync_resources(pat)
        encrypted_resources, errors, issues = prepare_hduhelp_sync(result)
        if not encrypted_resources:
            detail = next(iter(errors.values()), "HDUHelp 未返回可访问的数据。")
            raise HTTPException(status_code=401, detail=f"令牌验证失败：{detail}")
        identity = result.resources.get("identity")
        if not isinstance(identity, dict):
            identity = {}
        encrypted_pat = api_key_vault.encrypt(pat)
        connected_at = account_store.save_hduhelp_connection(
            user_id=user.user_id,
            access_token_encrypted=encrypted_pat,
            refresh_token_encrypted=None,
            token_type="Bearer",
            scopes=[],
            expires_at=datetime.max.replace(tzinfo=UTC),
            identity=identity,
            auth_mode="pat",
            token_hint=f"•••• {pat[-4:]}",
        )
        try:
            account_store.save_hduhelp_resources(
                user_id=user.user_id,
                resources=encrypted_resources,
                errors=errors,
                issue_codes=issues,
                expected_credential=(encrypted_pat, connected_at),
            )
        except KeyError as exc:
            raise campus_read_error("connection_changed") from exc
        return HDUHelpSyncResponse(
            status=hduhelp_status(user.user_id),
            synced_resources=sorted(encrypted_resources),
            errors=errors,
        )

    @app.get("/api/v1/hduhelp/callback", include_in_schema=False)
    async def hduhelp_callback(code: str = "", state: str = "") -> RedirectResponse:
        if not code or not state:
            return RedirectResponse(url="/?hduhelp=error", status_code=303)
        try:
            pending = account_store.consume_hduhelp_oauth_state(state)
            verifier = api_key_vault.decrypt(pending["verifier_encrypted"])
            tokens = await hduhelp_service.exchange_code(code, verifier)
            try:
                identity = await hduhelp_service.user_info(tokens.access_token)
            except HDUHelpError:
                identity = {}
            save_hduhelp_tokens(pending["user_id"], tokens, identity=identity)
        except (KeyError, ValueError, HDUHelpError):
            return RedirectResponse(url="/?hduhelp=error", status_code=303)
        return RedirectResponse(url="/?hduhelp=connected", status_code=303)

    @app.post("/api/v1/hduhelp/sync", response_model=HDUHelpSyncResponse)
    async def sync_hduhelp(user: CurrentUser) -> HDUHelpSyncResponse:
        try:
            access_token, credential = await hduhelp_access.token_for_connection(user.user_id)
        except HDUHelpError as exc:
            raise campus_read_error(campus_data_issue(exc)) from exc
        previous = {
            name: account_store.get_hduhelp_resource(user.user_id, name)
            for name in RESOURCE_REQUESTS
        }
        result = await hduhelp_service.sync_resources(access_token)
        if hduhelp_access.connection_credential(user.user_id) != credential:
            raise campus_read_error("connection_changed")
        encrypted, errors, issues = prepare_hduhelp_sync(result)
        synced = []
        for name in encrypted.keys() | errors.keys():
            saved = account_store.save_hduhelp_refresh(
                user_id=user.user_id, resource=name, encrypted_payload=encrypted.get(name),
                error=errors.get(name), issue=issues.get(name), expected_credential=credential,
                expected_snapshot=previous[name],
            )
            if saved and name in encrypted:
                synced.append(name)
        if hduhelp_access.connection_credential(user.user_id) != credential:
            raise campus_read_error("connection_changed")
        if not synced:
            issue = "auth_invalid" if "auth_invalid" in issues.values() else next(
                iter(issues.values()), "upstream_error"
            )
            raise campus_read_error(issue)
        return HDUHelpSyncResponse(
            status=hduhelp_status(user.user_id),
            synced_resources=sorted(synced),
            errors=errors,
        )

    def hduhelp_data(
        user_id: str, *, refreshed: tuple[str, str] | None = None,
        attempted: tuple[str, CampusDataIssue] | None = None,
    ) -> HDUHelpDataResponse:
        credential = hduhelp_access.connection_credential(user_id)
        connection = hduhelp_status(user_id)
        sync_errors = {
            name: message
            for name, message in account_store.get_hduhelp_sync_errors(user_id).items()
            if name in RESOURCE_REQUESTS
        }
        issues = account_store.get_hduhelp_issue_codes(user_id)
        cached = {item["resource"]: item for item in account_store.list_hduhelp_resources(user_id)}
        if credential != hduhelp_access.connection_credential(user_id):
            raise campus_read_error("connection_changed")
        resources: list[HDUHelpResourceSnapshot] = []
        presentation_resources: dict[str, object] = {}
        resource_statuses = {}
        now = datetime.now(UTC)
        for name in RESOURCE_REQUESTS:
            item = cached.get(name)
            stamp = item["synced_at"] if item else None
            issue = stored_campus_issue(issues.get(name), sync_errors.get(name))
            if attempted and attempted[0] == name:
                issue = attempted[1]
            if connection.connection_state in {"auth_invalid", "not_connected"}:
                issue = connection.connection_state
            data = None
            try:
                if item is not None and connection.configured:
                    data = json.loads(api_key_vault.decrypt(item["encrypted_data"]))
                    if not isinstance(data, dict | list):
                        raise ValueError("unsupported cache")
            except ValueError:
                issue = "cache_unreadable"
                sync_errors[name] = ISSUE_MESSAGES[issue]
                data = None
            if (
                issue != "cache_unreadable"
                and name in sync_errors
                and sync_errors[name] not in LEGACY_ISSUES
            ):
                persisted_issue = stored_campus_issue(issues.get(name), sync_errors[name])
                sync_errors[name] = ISSUE_MESSAGES[persisted_issue or "upstream_error"]
            data_status = campus_data_status(
                name, stamp, issue=issue, live=refreshed == (name, stamp) and issue is None, now=now
            )
            resource_statuses[name] = data_status
            if data is None:
                continue
            resources.append(
                HDUHelpResourceSnapshot(
                    resource=name,
                    data=data,
                    synced_at=data_status.updated_at,
                    evidence=[campus_status_evidence(name, data_status)],
                )
            )
            presentation_resources[name] = data
        sections, prompts = build_hduhelp_presentation(presentation_resources)
        sources = {item.resource: item.evidence for item in resources}
        for section in sections:
            section.evidence = sources.get(section.resource, [])
        return HDUHelpDataResponse(
            status=connection,
            resources=resources,
            sections=sections,
            suggested_prompts=prompts,
            sync_errors=sync_errors,
            resource_statuses=resource_statuses,
        )

    @app.get("/api/v1/hduhelp/data", response_model=HDUHelpDataResponse)
    async def get_hduhelp_data(user: CurrentUser) -> HDUHelpDataResponse:
        return hduhelp_data(user.user_id)

    @app.post("/api/v1/hduhelp/resources/{resource}/refresh", response_model=HDUHelpDataResponse)
    async def refresh_hduhelp_resource(resource: str, user: CurrentUser) -> HDUHelpDataResponse:
        if resource not in RESOURCE_REQUESTS:
            raise CampusFlowError(404, "没有该项校园资料。", "HDUHELP_RESOURCE_NOT_FOUND")
        turn = campus_refresh.turn(user.user_id)
        try:
            await turn.ensure((resource,))
            snapshot = turn.snapshot(user.user_id, resource)
            stamp = snapshot["synced_at"]
            issue = snapshot["data_status"]["issue"]
            return hduhelp_data(
                user.user_id,
                refreshed=(resource, stamp) if stamp is not None else None,
                attempted=(resource, issue) if issue else None,
            )
        finally:
            await turn.close()

    @app.get(
        "/api/v1/campus-services/classrooms",
        response_model=ClassroomSearchResponse,
    )
    async def get_unused_classrooms(
        user: CurrentUser,
        building_id: str | None = None,
        week: Annotated[int | None, Query(ge=1, le=30)] = None,
        weekday: Annotated[int | None, Query(ge=1, le=7)] = None,
        section: Annotated[list[int] | None, Query()] = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 30,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> ClassroomSearchResponse:
        params: dict[str, object] = {
            "status": "unused",
            "limit": limit,
            "offset": offset,
        }
        if building_id:
            params["buildingID"] = building_id
        if week is not None:
            params["week"] = week
        if weekday is not None:
            params["weekday"] = weekday
        if section:
            params["section"] = section
        try:
            envelope = await hduhelp_access.get_envelope(
                user.user_id,
                "/hduhelp-neo/academic/classroom",
                params=params,
            )
            items = classroom_items(envelope.get("data"))
            pagination = envelope.get("pagination")
            if not isinstance(pagination, dict):
                pagination = {}
            total = int(pagination.get("total") or 0)
        except (HDUHelpError, TimeoutError) as exc:
            raise campus_read_error(campus_data_issue(exc)) from exc
        except (ValueError, TypeError, OverflowError, OSError) as exc:
            raise campus_read_error("upstream_error") from exc
        period = f"第 {min(section)}–{max(section)} 节" if section else "当前时段"
        location = building_name(building_id) if building_id else "全部教学楼"
        data_status = campus_data_status("classrooms", datetime.now(UTC), live=True)
        return ClassroomSearchResponse(
            evidence=[campus_status_evidence("classrooms", data_status)],
            data_status=data_status,
            query_label=f"{location} · {period}",
            items=items,
            total=total,
            has_more=bool(pagination.get("hasMore")),
        )

    @app.get(
        "/api/v1/campus-services/classrooms/{location_id}/usage",
        response_model=ClassroomUsageResponse,
    )
    async def get_classroom_usage(
        location_id: str,
        user: CurrentUser,
        school_year: str | None = None,
        semester: str | None = None,
    ) -> ClassroomUsageResponse:
        params: dict[str, object] = {"locationID": location_id}
        if school_year:
            params["schoolYear"] = school_year
        if semester:
            params["semester"] = semester
        try:
            payload = await hduhelp_access.get(
                user.user_id,
                "/hduhelp-neo/academic/classroom/usage",
                params=params,
            )
            items = classroom_usage_items(payload)
        except (HDUHelpError, TimeoutError) as exc:
            raise campus_read_error(campus_data_issue(exc)) from exc
        except (ValueError, TypeError, OverflowError, OSError) as exc:
            raise campus_read_error("upstream_error") from exc
        data_status = campus_data_status("classroom_usage", datetime.now(UTC), live=True)
        return ClassroomUsageResponse(
            evidence=[campus_status_evidence("classroom_usage", data_status)],
            data_status=data_status,
            location_id=location_id,
            items=items,
        )

    @app.get(
        "/api/v1/campus-services/electricity",
        response_model=ElectricityOverview,
    )
    async def get_electricity(user: CurrentUser) -> ElectricityOverview:
        connected_at = account_store.get_hduhelp_status(user.user_id).get("connected_at")
        try:
            binding, balance, history = await asyncio.gather(
                hduhelp_access.get(
                    user.user_id,
                    "/hduhelp-neo/campuslife/electric/binding",
                ),
                hduhelp_access.get(
                    user.user_id,
                    "/hduhelp-neo/campuslife/electric/balance",
                ),
                hduhelp_access.get(
                    user.user_id,
                    "/hduhelp-neo/campuslife/electric/history",
                ),
            )
            result = ElectricityOverview.model_validate(
                electricity_overview(binding, balance, history)
            )
        except (HDUHelpError, TimeoutError) as exc:
            raise campus_read_error(campus_data_issue(exc)) from exc
        except (ValueError, TypeError, OverflowError, OSError) as exc:
            raise campus_read_error("upstream_error") from exc
        if connected_at != account_store.get_hduhelp_status(user.user_id).get("connected_at"):
            raise campus_read_error("connection_changed")
        result.data_status = campus_data_status("electricity", datetime.now(UTC), live=True)
        result.evidence = [campus_status_evidence("electricity", result.data_status)]
        return result

    @app.delete("/api/v1/hduhelp/connection", status_code=204)
    async def disconnect_hduhelp(user: CurrentUser) -> Response:
        connection = account_store.get_hduhelp_connection_secret(user.user_id)
        if connection is None:
            raise HTTPException(status_code=404, detail="尚未连接 HDUHelp。")
        encrypted_refresh = connection.get("refresh_token_encrypted")
        if connection.get("auth_mode") != "pat" and hduhelp_service.configured:
            try:
                if encrypted_refresh:
                    token = api_key_vault.decrypt(encrypted_refresh)
                    await hduhelp_service.revoke(token, "refresh_token")
                else:
                    token = api_key_vault.decrypt(connection["access_token_encrypted"])
                    await hduhelp_service.revoke(token, "access_token")
            except (HDUHelpError, ValueError):
                pass
        account_store.delete_hduhelp_connection(user.user_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get(
        "/api/v1/schedule-subscriptions",
        response_model=ScheduleSubscriptionStatus,
    )
    async def get_schedule_subscription(user: CurrentUser) -> ScheduleSubscriptionStatus:
        return subscription_status(user.user_id)

    @app.post(
        "/api/v1/schedule-subscriptions/preview",
        response_model=ScheduleSubscriptionPreview,
    )
    async def preview_schedule_subscription(
        payload: ScheduleSubscriptionRequest,
        user: CurrentUser,
    ) -> ScheduleSubscriptionPreview:
        del user
        try:
            return await schedule_subscription_service.fetch(payload.url.get_secret_value())
        except ScheduleSubscriptionError as exc:
            raise CampusFlowError(422, str(exc), exc.code) from exc

    @app.put(
        "/api/v1/schedule-subscriptions",
        response_model=ScheduleSubscriptionSyncResponse,
    )
    async def save_schedule_subscription(
        payload: ScheduleSubscriptionRequest,
        user: CurrentUser,
    ) -> ScheduleSubscriptionSyncResponse:
        raw_url = payload.url.get_secret_value()
        expected_revision = timetable_service.snapshot(user.user_id).revision
        expected_subscription = account_store.get_schedule_subscription_secret(user.user_id)
        try:
            preview = await schedule_subscription_service.fetch(raw_url)
            entries = require_complete_subscription(preview)
            imported_count = timetable_service.replace_subscription(
                user.user_id,
                entries=entries,
                expected_revision=expected_revision,
                expected_subscription=expected_subscription,
                encrypted_url=api_key_vault.encrypt(raw_url),
            )
        except ScheduleSubscriptionError as exc:
            raise CampusFlowError(422, str(exc), exc.code) from exc
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500,
                "未能核实订阅保存结果，请读取当前课表和订阅状态后再操作。",
                "TIMETABLE_SAVE_FAILED",
            ) from exc
        return ScheduleSubscriptionSyncResponse(
            status=subscription_status(user.user_id),
            imported_count=imported_count,
            warnings=preview.warnings,
        )

    @app.post(
        "/api/v1/schedule-subscriptions/sync",
        response_model=ScheduleSubscriptionSyncResponse,
    )
    async def sync_schedule_subscription(
        user: CurrentUser,
    ) -> ScheduleSubscriptionSyncResponse:
        encrypted = account_store.get_schedule_subscription_secret(user.user_id)
        if not encrypted:
            raise HTTPException(status_code=404, detail="尚未配置课表订阅。")
        expected_revision = timetable_service.snapshot(user.user_id).revision
        try:
            raw_url = api_key_vault.decrypt(encrypted)
            preview = await schedule_subscription_service.fetch(raw_url)
            entries = require_complete_subscription(preview)
            imported_count = timetable_service.replace_subscription(
                user.user_id,
                entries=entries,
                expected_revision=expected_revision,
                expected_subscription=encrypted,
                encrypted_url=encrypted,
            )
        except ScheduleSubscriptionError as exc:
            raise CampusFlowError(422, str(exc), exc.code) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=503,
                detail="已保存的课表订阅凭据无法解密，请重新连接。",
            ) from exc
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "未能核实同步结果，请读取当前课表和订阅状态后再操作。", "TIMETABLE_SAVE_FAILED"
            ) from exc
        return ScheduleSubscriptionSyncResponse(
            status=subscription_status(user.user_id),
            imported_count=imported_count,
            warnings=preview.warnings,
        )

    @app.delete("/api/v1/schedule-subscriptions", status_code=204)
    async def disconnect_schedule_subscription(user: CurrentUser) -> Response:
        try:
            account_store.delete_schedule_subscription(user.user_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="尚未配置课表订阅。") from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/api/v1/admin/users", response_model=list[AdminUserSummary])
    async def admin_users(user: CurrentUser) -> list[AdminUserSummary]:
        if user.role != "admin":
            raise HTTPException(status_code=403, detail="仅管理员可查看用户列表。")
        return [AdminUserSummary(**item) for item in account_store.list_users()]

    def require_supported_campus(user: UserRecord) -> None:
        if not campus_supported(user.school, user.campus):
            raise CampusFlowError(
                404, "当前学校或校区还没有可用的校园数据包。", "DATA_SCOPE_UNSUPPORTED"
            )

    @app.get("/api/v1/weather", response_model=WeatherForecast)
    async def weather_forecast(user: CurrentUser, date: str | None = None) -> WeatherForecast:
        value = date or datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
        try:
            day = Date.fromisoformat(value)
            if day.isoformat() != value:
                raise ValueError("non-canonical date")
        except ValueError as exc:
            raise CampusFlowError(422, "日期格式应为 YYYY-MM-DD。", "WEATHER_DATE_INVALID") from exc
        return await weather_service.forecast(day, user.school or "", user.campus or "")

    @app.get("/api/v1/campus-data", response_model=CampusDataSnapshot)
    async def campus_data(user: CurrentUser, response: Response) -> CampusDataSnapshot:
        require_supported_campus(user)
        response.headers["Cache-Control"] = "no-store"
        return store.campus_data_snapshot(user.user_id)

    @app.get("/api/v1/campus-data/places", response_model=list[CampusDataPlace])
    async def campus_data_places(
        user: CurrentUser,
        response: Response,
        query: str = "",
        origin: str = "",
    ) -> list[CampusDataPlace]:
        require_supported_campus(user)
        response.headers["Cache-Control"] = "no-store"
        return store.campus_data_places(query, origin, user_id=user.user_id)

    @app.get("/api/v1/campus-data/places/{place_id}/candidates",
             response_model=CampusPlaceCandidates)
    async def campus_place_candidates(
        place_id: str,
        user: CurrentUser,
        response: Response,
        page: Annotated[int, Query(ge=0, le=4)] = 0,
        query: Annotated[str, Query(max_length=300)] = "",
    ) -> CampusPlaceCandidates:
        require_supported_campus(user)
        response.headers["Cache-Control"] = "no-store"
        try:
            return await asyncio.to_thread(
                store.campus_place_candidates, place_id, user_id=user.user_id,
                query=query, page=page, deadline=store.campus_route_deadline())
        except KeyError:
            raise BaiduMapsError("MAP_PLACE_UNRESOLVED", status_code=404) from None

    @app.put("/api/v1/campus-data/places/{place_id}/selection",
             response_model=CampusPlaceSelection)
    async def campus_place_selection(
        place_id: str,
        payload: CampusPlaceSelectionRequest,
        user: CurrentUser,
        response: Response,
    ) -> CampusPlaceSelection:
        require_supported_campus(user)
        response.headers["Cache-Control"] = "no-store"
        return await asyncio.to_thread(
            store.select_campus_place, place_id, payload.selection_token, user_id=user.user_id)

    @app.get("/api/v1/campus-data/notices", response_model=list[CampusNotice])
    async def campus_data_notices(
        user: CurrentUser,
        keyword: str = "",
        active_only: bool = False,
    ) -> list[CampusNotice]:
        require_supported_campus(user)
        return store.campus_notices(keyword, active_only)

    @app.get("/api/v1/campus-data/route", response_model=CampusRoute)
    async def campus_data_route(
        user: CurrentUser,
        response: Response,
        origin: str,
        destination: str,
    ) -> CampusRoute:
        require_supported_campus(user)
        response.headers["Cache-Control"] = "no-store"
        try:
            deadline = store.campus_route_deadline()
            return await asyncio.to_thread(store.plan_campus_route, origin, destination,
                                           deadline=deadline, user_id=user.user_id)
        except KeyError as exc:
            if exc.args and exc.args[0] == "campus_route_place_not_found":
                raise BaiduMapsError(
                    "MAP_PLACE_UNRESOLVED",
                    status_code=404,
                    message="未找到起点或终点，请使用校园地点列表中的名称或简称。",
                ) from exc
            raise BaiduMapsError("MAP_NO_ROUTE") from exc

    @app.get(
        "/api/v1/campus-data/corrections",
        response_model=list[CampusCorrection],
    )
    async def campus_data_corrections(user: CurrentUser) -> list[CampusCorrection]:
        return store.list_campus_corrections(user.user_id)

    @app.post(
        "/api/v1/campus-data/corrections",
        response_model=CampusCorrection,
        status_code=201,
    )
    async def submit_campus_data_correction(
        payload: CampusCorrectionCreate,
        user: CurrentUser,
    ) -> CampusCorrection:
        require_supported_campus(user)
        return store.submit_campus_correction(
            user_id=user.user_id,
            **payload.model_dump(),
        )

    @app.post("/api/v1/onboarding/parse-timetable", response_model=TimetableParseResult)
    async def parse_timetable(
        payload: ImageParseRequest,
        user: CurrentUser,
    ) -> TimetableParseResult:
        try:
            return await vision_service.parse_timetable(
                api_key=load_api_key(user),
                image_data=payload.image_data,
            )
        except ImageValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=502, detail="课表解析结果格式无效，请重试。") from exc
        except asyncio.CancelledError:
            raise
        except HTTPException:
            raise
        except Exception as exc:
            raise _deepseek_exception(exc) from exc

    @app.post("/api/v1/onboarding/parse-map", response_model=CampusMapParseResult)
    async def parse_map(
        payload: ImageParseRequest,
        user: CurrentUser,
    ) -> CampusMapParseResult:
        try:
            return await vision_service.parse_map(
                api_key=load_api_key(user),
                image_data=payload.image_data,
            )
        except ImageValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=502, detail="地图解析结果格式无效，请重试。") from exc
        except asyncio.CancelledError:
            raise
        except HTTPException:
            raise
        except Exception as exc:
            raise _deepseek_exception(exc) from exc

    @app.get("/api/v1/onboarding/campus-data", response_model=CampusDataSnapshot)
    async def onboarding_campus_data(
        user: CurrentUser,
        school: Annotated[str, Query(min_length=1, max_length=100)],
        campus: Annotated[str, Query(min_length=1, max_length=100)],
    ) -> CampusDataSnapshot:
        # First-time users have no saved campus yet. Inspect the selected public
        # reference package without prematurely changing their profile/CAS baseline.
        if not campus_supported(school, campus):
            raise CampusFlowError(
                404, "当前学校或校区还没有可用的校园数据包。", "DATA_SCOPE_UNSUPPORTED"
            )
        snapshot = store.campus_data_snapshot(user.user_id)
        return snapshot.model_copy(update={"corrections": []})

    @app.get("/api/v1/onboarding", response_model=OnboardingSnapshot)
    async def onboarding_snapshot(user: CurrentUser) -> OnboardingSnapshot:
        return timetable_service.onboarding_snapshot(user.user_id)

    @app.get("/api/v1/onboarding/operations/{operation_id}", response_model=OnboardingSaveReceipt)
    async def onboarding_receipt(operation_id: UUID, user: CurrentUser) -> OnboardingSaveReceipt:
        return timetable_service.onboarding_receipt(user.user_id, operation_id)

    @app.put("/api/v1/onboarding", response_model=OnboardingResponse)
    async def complete_onboarding(
        payload: OnboardingRequest,
        user: CurrentUser,
    ) -> OnboardingResponse:
        if payload.operation_id is not None or payload.expected_revision is not None:
            try:
                return timetable_service.save_onboarding(user.user_id, payload)
            except sqlite3.Error as exc:
                raise CampusFlowError(
                    500,
                    "首次配置保存结果尚未核实，请按原操作编号查询后再决定重试。",
                    "ONBOARDING_FAILED",
                ) from exc
        if not payload.timetable:
            raise HTTPException(status_code=422, detail="请至少确认一条课程记录。")
        if not payload.campus_map.places:
            raise HTTPException(status_code=422, detail="请至少确认一个校园地点。")

        timetable = [item.model_dump(mode="json") for item in payload.timetable]
        campus_map = payload.campus_map.model_dump(mode="json")
        updated = account_store.update_onboarding(
            user_id=user.user_id,
            school=payload.school,
            campus=payload.campus,
            semester=payload.semester,
            timetable=timetable,
            campus_map=campus_map,
        )
        store.set_user_context(user.user_id, timetable=timetable, campus_map=campus_map)
        return OnboardingResponse(
            user=_user_profile(updated),
            timetable_count=len(timetable),
            campus_place_count=len(payload.campus_map.places),
        )

    @app.get("/api/v1/tools")
    async def list_tools(user: CurrentUser) -> dict[str, list[str]]:
        allowed = agent_service.allowed_tools_for_user(user.user_id)
        return {"tools": sorted(allowed or [])}

    @app.get("/api/v1/skills", response_model=list[SkillSummary])
    async def skills(
        user: CurrentUser,
        query: str = "",
        category: str = "",
    ) -> list[SkillSummary]:
        return skill_store.list_skills(user.user_id, query=query, category=category)

    @app.get("/api/v1/skills/audit", response_model=list[SkillAuditEntry])
    async def skill_audit(user: CurrentUser) -> list[SkillAuditEntry]:
        return skill_store.list_audit(user.user_id)

    @app.get("/api/v1/skills/{skill_id}", response_model=SkillSummary)
    async def skill_detail(skill_id: str, user: CurrentUser) -> SkillSummary:
        try:
            return skill_store.get_skill(user.user_id, skill_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Skill 不存在。") from exc

    @app.post("/api/v1/skills/{skill_id}/install", response_model=SkillSummary)
    async def install_skill(
        skill_id: str,
        payload: SkillInstallRequest,
        user: CurrentUser,
    ) -> SkillSummary:
        try:
            return skill_store.install(
                user.user_id,
                skill_id,
                payload.accepted_permissions,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Skill 不存在。") from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.put("/api/v1/skills/{skill_id}", response_model=SkillSummary)
    @app.patch("/api/v1/skills/{skill_id}", response_model=SkillSummary)
    async def update_skill_state(
        skill_id: str,
        payload: SkillStateUpdate,
        user: CurrentUser,
    ) -> SkillSummary:
        try:
            return skill_store.set_enabled(user.user_id, skill_id, payload.enabled)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Skill 尚未安装。") from exc

    @app.post("/api/v1/skills/{skill_id}/upgrade", response_model=SkillSummary)
    async def upgrade_skill(skill_id: str, user: CurrentUser) -> SkillSummary:
        try:
            return skill_store.upgrade(user.user_id, skill_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Skill 尚未安装。") from exc

    @app.delete("/api/v1/skills/{skill_id}", status_code=204)
    async def uninstall_skill(skill_id: str, user: CurrentUser) -> Response:
        try:
            skill_store.uninstall(user.user_id, skill_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Skill 尚未安装。") from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/v1/agent-runs", response_model=RunSnapshot)
    async def start_agent_run(payload: AgentRunRequest, user: CurrentUser) -> RunSnapshot:
        if not user.onboarding_complete:
            raise HTTPException(status_code=403, detail="请先完成首次配置。")
        # An existing run remains queryable even after the user removes a model key.
        existing = run_service.existing(user.user_id, payload)
        if existing is not None:
            return existing
        load_user_context(user)
        return run_service.start(user.user_id, payload, selected_model_key(user, payload.model))

    @app.get("/api/v1/agent-runs", response_model=list[RunSnapshot])
    async def recent_agent_runs(
        user: CurrentUser,
        limit: int = Query(default=20, ge=1, le=50),
    ) -> list[RunSnapshot]:
        return run_service.recent(user.user_id, limit)

    @app.get("/api/v1/agent-runs/{run_id}", response_model=RunSnapshot)
    async def get_agent_run(run_id: UUID, user: CurrentUser) -> RunSnapshot:
        return run_service.get(user.user_id, str(run_id))

    @app.get("/api/v1/agent-runs/{run_id}/memory", response_model=MemoryTurnReceipt)
    async def agent_run_memory(run_id: UUID, user: CurrentUser) -> MemoryTurnReceipt:
        # Validate ownership even for legacy runs which have no receipt.
        run_service.get(user.user_id, str(run_id))
        return memory_store.turn_receipt(user.user_id, str(run_id))

    @app.get("/api/v1/agent-runs/{run_id}/events", response_model=RunEventsPage)
    async def agent_run_events(
        run_id: UUID,
        user: CurrentUser,
        after_seq: int = Query(default=0, ge=0),
    ) -> RunEventsPage:
        return run_service.events(user.user_id, str(run_id), after_seq)

    @app.post("/api/v1/agent-runs/{run_id}/cancel", response_model=RunSnapshot)
    async def cancel_agent_run(run_id: UUID, user: CurrentUser) -> RunSnapshot:
        return await run_service.cancel(user.user_id, str(run_id))

    @app.post("/api/v1/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest, user: CurrentUser) -> ChatResponse:
        input_started_at = datetime.now(UTC)
        if not user.onboarding_complete:
            raise HTTPException(status_code=403, detail="请先完成首次配置。")
        load_user_context(user)
        memory_source = "chat:" + str(uuid4())
        memory_token = CURRENT_MEMORY_TURN.set(MemoryTurn(
            user.user_id, request.session_id, request.message, memory_source))
        memory_prepared = False
        try:
            frozen = run_service.prepare_session(user.user_id, request)
            memory_service.prepare_turn(user.user_id, memory_source)
            memory_prepared = True
            memory_service.prepare_context(
                user.user_id, memory_source, request.session_id, request.message,
                frozen.messages, frozen.context_revision)
            reply = await agent_service.chat(
                user_id=user.user_id,
                session_id=request.session_id,
                api_key=selected_model_key(user, request.model),
                model_name=request.model,
                message=request.message,
                frozen_history=frozen.messages,
                persist_history=False,
            )
            for trace in reply.tool_traces:
                trace.display = present_tool_trace(trace, reply.pending_actions)
            reply.message = memory_service.reply_for_turn(
                user.user_id, memory_source, request.message, reply, pending_extraction=True)
            run_service.sessions.append_checked(
                frozen, request.message, reply.message, request.model,
                [trace.display for trace in reply.tool_traces if trace.display is not None],
                on_append=lambda: memory_service.finish_run_inner(
                    user.user_id, memory_source, request.session_id, request.message,
                    request.model, True,
                ),
                user_created_at=input_started_at,
            )
        except SessionError:
            raise
        except AgentConfigurationError as exc:
            raise CampusFlowError(
                status_code=exc.status_code,
                detail=exc.detail,
                code=exc.code,
            ) from exc
        except AgentBudgetExceeded as exc:
            raise CampusFlowError(
                status_code=413,
                detail="本轮上下文已达到上限，请缩小查询范围或新建会话后再试。",
                code="CONTEXT_BUDGET_EXCEEDED",
            ) from exc
        except TimeoutError as exc:
            raise CampusFlowError(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Agent request timed out",
                code="REQUEST_TIMEOUT",
            ) from exc
        except asyncio.CancelledError:
            raise
        except HTTPException:
            raise
        except Exception as exc:
            raise _deepseek_exception(exc) from exc
        finally:
            CURRENT_MEMORY_TURN.reset(memory_token)
            if memory_prepared:
                with memory_service.store.lock, memory_service.store.connection:
                    memory_service.finish_run_inner(user.user_id, memory_source,
                        request.session_id, request.message, request.model, False)

        return ChatResponse(
            session_id=request.session_id,
            message=reply.message,
            tool_traces=reply.tool_traces,
            pending_actions=reply.pending_actions,
        )

    @app.get(
        "/api/v1/sessions/{session_id}/history",
        response_model=list[HistoryMessage],
    )
    async def history(session_id: str, user: CurrentUser) -> list[HistoryMessage]:
        return store.get_history(user.user_id, session_id)

    @app.get("/api/v1/sessions/{session_id}/context", response_model=SessionContext)
    async def session_context(session_id: str, user: CurrentUser) -> SessionContext:
        return run_service.session_context(user.user_id, session_id)

    @app.get("/api/v1/sessions", response_model=list[SessionSummary])
    async def sessions(user: CurrentUser, query: str = "") -> list[SessionSummary]:
        return store.list_sessions(user.user_id, query)

    @app.put("/api/v1/sessions/{session_id}", response_model=SessionSummary)
    async def rename_session(
        session_id: str,
        payload: SessionRenameRequest,
        user: CurrentUser,
    ) -> SessionSummary:
        try:
            return store.rename_session(user.user_id, session_id, payload.title)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="会话不存在。") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/api/v1/sessions/{session_id}", status_code=204)
    async def delete_session(session_id: str, user: CurrentUser) -> Response:
        try:
            await run_service.delete_session(user.user_id, session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="会话不存在。") from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/api/v1/tasks")
    async def tasks(user: CurrentUser) -> dict[str, list[dict]]:
        return {"tasks": store.get_tasks(user.user_id)}

    @app.get("/api/v1/planning", response_model=PlanningOverview)
    async def planning(user: CurrentUser) -> PlanningOverview:
        load_user_context(user)
        return store.planning_overview(user.user_id)

    @app.get("/api/v1/planning/conflicts", response_model=PlanningConflictsResponse)
    async def planning_conflicts(user: CurrentUser) -> PlanningConflictsResponse:
        return replanning_service.conflicts(user.user_id)

    @app.post("/api/v1/planning/replans", response_model=ReplanPreview)
    async def preview_replan(user: CurrentUser) -> ReplanPreview:
        return replanning_service.preview(user.user_id)

    @app.get("/api/v1/planning/replans/{replan_id}", response_model=ReplanPreview)
    async def replan_state(replan_id: str, user: CurrentUser) -> ReplanPreview:
        return replanning_service.get(user.user_id, replan_id)

    @app.post("/api/v1/planning/replans/{replan_id}/confirm", response_model=ReplanPreview)
    async def confirm_replan(replan_id: str, user: CurrentUser) -> ReplanPreview:
        try:
            return replanning_service.confirm(user.user_id, replan_id)
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "未能完成改期确认，请先核对本次改期状态再重试。", "REPLAN_FAILED"
            ) from exc

    @app.post("/api/v1/planning/actions", response_model=PendingAction)
    async def preview_planning_action(
        payload: PlanningActionRequest, user: CurrentUser
    ) -> PendingAction:
        try:
            return action_service.preview(user.user_id, payload)
        except sqlite3.Error as exc:
            raise CampusFlowError(500, "预览保存失败，请稍后重试。", "ACTION_FAILED") from exc

    @app.post("/api/v1/tasks", response_model=PlanningTask, status_code=201)
    async def create_task(payload: TaskCreateRequest, user: CurrentUser) -> PlanningTask:
        try:
            action = action_service.execute(
                user.user_id,
                PlanningActionRequest(
                    operation="create_task", task=ActionTaskRequest(**payload.model_dump())
                ),
            )
            return next(
                task
                for task in action_service.tasks(user.user_id)
                if task.task_id == action.receipt.task_ids[0]
            )
        except ActionError as exc:
            if exc.code == "ACTION_CONFLICT":
                # Preserve the existing direct endpoint's conflict projection;
                # new preview/confirm endpoints use stable string detail + code.
                raise HTTPException(
                    409, detail={"message": exc.detail, "conflicts": [exc.detail]}
                ) from exc
            raise
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "保存结果暂时无法核实，请先读取规划核对。", "ACTION_FAILED"
            ) from exc

    @app.get("/api/v1/reviews", response_model=ReviewSnapshot)
    async def review(
        user: CurrentUser,
        period: str = Query(pattern=r"^(day|week)$"),
        anchor: str = Query(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),
    ) -> ReviewSnapshot:
        return review_service.snapshot(user.user_id, period, anchor)

    @app.post("/api/v1/focus-records/{record_id}/operations", response_model=FocusOperation)
    async def submit_focus_operation(
        record_id: FocusUUID, payload: FocusRequest, user: CurrentUser
    ) -> FocusOperation:
        return focus_service.submit(user.user_id, record_id, payload)

    @app.get("/api/v1/focus-operations/{operation_id}", response_model=FocusOperation)
    async def focus_operation(operation_id: FocusUUID, user: CurrentUser) -> FocusOperation:
        return focus_service.operation(user.user_id, operation_id)

    @app.get("/api/v1/focus-records/active", response_model=FocusActive)
    async def focus_active(user: CurrentUser) -> FocusActive:
        return focus_service.active(user.user_id)

    @app.get("/api/v1/focus-records", response_model=FocusList)
    async def focus_list(
        user: CurrentUser,
        cursor: Annotated[str, Query(max_length=2048)] = "",
        snapshot_token: Annotated[str, Query(pattern=r"^(?:[0-9a-f]{64})?$")] = "",
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> FocusList:
        return focus_service.list(
            user.user_id, cursor=cursor, snapshot_token=snapshot_token, limit=limit
        )

    @app.get("/api/v1/focus-records/{record_id}", response_model=FocusDetail)
    async def focus_detail(record_id: FocusUUID, user: CurrentUser) -> FocusDetail:
        return focus_service.detail(user.user_id, record_id)

    @app.post("/api/v1/tasks/{task_id}/status-operations", response_model=TaskStatusOperation)
    async def create_task_status_operation(
        task_id: str, payload: TaskStatusRequest, user: CurrentUser
    ) -> TaskStatusOperation:
        try:
            return task_status_service.create(user.user_id, task_id, payload)
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "状态操作结果暂时无法核实，请保留原操作标识并查询回执。", "TASK_STATUS_FAILED"
            ) from exc

    @app.get("/api/v1/task-status-operations/{operation_id}", response_model=TaskStatusOperation)
    async def task_status_operation(operation_id: UUID, user: CurrentUser) -> TaskStatusOperation:
        try:
            return task_status_service.get(user.user_id, str(operation_id))
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "本次状态回执暂时无法读取，请稍后继续核对。", "TASK_STATUS_FAILED"
            ) from exc

    @app.post(
        "/api/v1/task-status-operations/{operation_id}/confirm", response_model=TaskStatusOperation
    )
    async def confirm_task_status_operation(
        operation_id: UUID, payload: TaskStatusConfirmRequest, user: CurrentUser
    ) -> TaskStatusOperation:
        try:
            return task_status_service.confirm(
                user.user_id, str(operation_id), payload.acknowledgements
            )
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "恢复结果暂时无法核实，请先查询原操作回执。", "TASK_STATUS_FAILED"
            ) from exc

    @app.post(
        "/api/v1/task-status-operations/{operation_id}/cancel", response_model=TaskStatusOperation
    )
    async def cancel_task_status_operation(
        operation_id: UUID, payload: TaskStatusCancelRequest, user: CurrentUser
    ) -> TaskStatusOperation:
        try:
            return task_status_service.cancel(user.user_id, str(operation_id))
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "取消结果暂时无法核实，请继续查询原操作状态。", "TASK_STATUS_FAILED"
            ) from exc

    @app.put("/api/v1/tasks/{task_id}", response_model=PlanningTask)
    @app.patch("/api/v1/tasks/{task_id}", response_model=PlanningTask)
    async def update_task(
        task_id: str,
        payload: TaskStatusUpdate,
        user: CurrentUser,
    ) -> PlanningTask:
        try:
            return action_service.set_completed(user.user_id, task_id, payload.completed)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="待办不存在。") from exc
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "状态修改结果暂时无法核实，请读取规划核对。", "TASK_STATUS_FAILED"
            ) from exc

    @app.delete("/api/v1/tasks/{task_id}", status_code=204)
    async def delete_task(task_id: str, user: CurrentUser) -> Response:
        try:
            action_service.execute(
                user.user_id, PlanningActionRequest(operation="delete_task", task_id=task_id)
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="待办不存在。") from exc
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "删除结果暂时无法核实，请读取规划核对。", "ACTION_FAILED"
            ) from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.delete("/api/v1/plans/{plan_id}", status_code=204)
    async def delete_plan(plan_id: str, user: CurrentUser) -> Response:
        try:
            action_service.execute(
                user.user_id, PlanningActionRequest(operation="delete_plan", plan_id=plan_id)
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="计划不存在。") from exc
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "删除结果暂时无法核实，请读取规划核对。", "ACTION_FAILED"
            ) from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/api/v1/actions/{proposal_id}", response_model=PendingAction)
    async def action_state(proposal_id: str, user: CurrentUser) -> PendingAction:
        return action_service.get(user.user_id, proposal_id)

    @app.post("/api/v1/actions/{proposal_id}/course-permissions", response_model=PendingAction)
    async def course_permissions(
        proposal_id: str, payload: CoursePermissionRequest, user: CurrentUser
    ) -> PendingAction:
        try:
            return action_service.course_permissions(user.user_id, proposal_id, payload)
        except sqlite3.Error as exc:
            raise CampusFlowError(
                500, "许可预览结果暂时无法核实，请核对原提案状态。", "ACTION_FAILED"
            ) from exc

    @app.post("/api/v1/actions/{proposal_id}/confirm", response_model=ConfirmActionResponse)
    async def confirm_action(
        proposal_id: str, user: CurrentUser, payload: ActionConfirmRequest | None = None
    ) -> ConfirmActionResponse:
        try:
            action = (
                store.confirm_proposal(proposal_id, user.user_id, payload.course_acknowledgements)
                if payload and payload.course_acknowledgements
                else store.confirm_proposal(proposal_id, user.user_id)
            )
        except ActionError:
            raise
        except Exception as exc:
            raise CampusFlowError(
                500, "无法核实提案执行结果，请用本提案 ID 核对回执。", "ACTION_FAILED"
            ) from exc
        if action.action == "delete":
            message = (
                "计划已删除，子任务已保留为独立待办。" if action.kind == "plan" else "待办已删除。"
            )
        elif action.action == "update":
            message = (
                "计划信息已更新，子任务保持不变。" if action.kind == "plan" else "待办已更新。"
            )
        else:
            message = (
                "计划已确认并写入执行中心。"
                if action.kind == "plan"
                else "待办已确认并写入执行中心。"
            )
        return ConfirmActionResponse(
            action=action, applied=True, message=message, receipt=action.receipt
        )

    @app.post("/api/v1/actions/{proposal_id}/cancel", response_model=ConfirmActionResponse)
    async def cancel_action(proposal_id: str, user: CurrentUser) -> ConfirmActionResponse:
        try:
            action = store.cancel_proposal(proposal_id, user.user_id)
        except ActionError:
            raise
        except Exception as exc:
            raise CampusFlowError(
                500, "无法核实取消结果，请核对最新状态。", "ACTION_FAILED"
            ) from exc
        return ConfirmActionResponse(
            action=action, applied=False, message="提案已取消。", receipt=action.receipt
        )

    return app
