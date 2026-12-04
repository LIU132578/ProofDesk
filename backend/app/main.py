import time
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.customers import router as customers_v1_router
from app.api.v1.evaluations import router as evaluations_v1_router
from app.api.v1.health import build_health_response, router as health_v1_router
from app.api.v1.investigations import router as investigations_v1_router
from app.api.v1.issues import router as issues_v1_router
from app.api.v1.releases import router as releases_v1_router
from app.api.v1.system import router as system_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import BusinessInvariantError
from app.core.security import (
    SlidingWindowRateLimiter,
    classify_rate_limit_tier,
    configure_security_logger,
    sanitize_text,
)
from app.schemas.health import HealthResponse
from app.schemas.insights import ErrorResponse


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    sec_logger = configure_security_logger(settings.log_level)
    rate_limiter = SlidingWindowRateLimiter(window_seconds=60.0)

    app = FastAPI(
        title="ProofDesk API",
        version=settings.app_version,
        description="面向硬件技术支持团队的问题洞察与调查平台后端服务",
    )
    app.state.rate_limiter = rate_limiter
    app.state.settings = settings

    @app.middleware("http")
    async def security_and_governance_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or f"req-{uuid4().hex[:10]}"
        started = time.perf_counter()

        # 1. Request payload size guard (M7a input boundary)
        content_length = request.headers.get("content-length")
        if content_length and content_length.isdigit():
            if int(content_length) > settings.max_request_body_bytes:
                sec_logger.warning(
                    "payload_too_large request_id=%s path=%s size=%s limit=%s",
                    request_id,
                    request.url.path,
                    content_length,
                    settings.max_request_body_bytes,
                )
                body = ErrorResponse(
                    code="PAYLOAD_TOO_LARGE",
                    message=f"请求体大小超出上限（最大允许 {settings.max_request_body_bytes} 字节）",
                    detail={"max_bytes": settings.max_request_body_bytes},
                )
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content=body.model_dump(),
                    headers={"X-Request-ID": request_id},
                )

        if request.method in ("POST", "PUT", "PATCH"):
            raw_body = await request.body()
            if len(raw_body) > settings.max_request_body_bytes:
                sec_logger.warning(
                    "payload_too_large_body request_id=%s path=%s size=%s limit=%s",
                    request_id,
                    request.url.path,
                    len(raw_body),
                    settings.max_request_body_bytes,
                )
                body = ErrorResponse(
                    code="PAYLOAD_TOO_LARGE",
                    message=f"请求体大小超出上限（最大允许 {settings.max_request_body_bytes} 字节）",
                    detail={"max_bytes": settings.max_request_body_bytes},
                )
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content=body.model_dump(),
                    headers={"X-Request-ID": request_id},
                )

        # 2. Sliding-window API rate limit (M7a)
        rate_headers: dict[str, str] = {"X-Request-ID": request_id}
        if settings.rate_limit_enabled:
            tier = classify_rate_limit_tier(request.method, request.url.path)
            if tier != "exempt":
                limit_map = {
                    "read": settings.rate_limit_read_per_minute,
                    "write": settings.rate_limit_write_per_minute,
                    "agent": settings.rate_limit_agent_per_minute,
                }
                tier_limit = limit_map.get(tier, settings.rate_limit_read_per_minute)
                client_host = request.client.host if request.client else "local"
                allowed, remaining, retry_after = rate_limiter.check_and_record(
                    client_key=client_host,
                    tier=tier,
                    limit_per_window=tier_limit,
                )
                rate_headers["X-RateLimit-Limit"] = str(tier_limit)
                rate_headers["X-RateLimit-Remaining"] = str(remaining)
                if not allowed:
                    rate_headers["Retry-After"] = str(retry_after)
                    sec_logger.warning(
                        "rate_limit_exceeded request_id=%s client=%s tier=%s path=%s",
                        request_id,
                        client_host,
                        tier,
                        request.url.path,
                    )
                    body = ErrorResponse(
                        code="RATE_LIMITED",
                        message=f"请求过于频繁（{tier} 接口每分钟上限 {tier_limit} 次），请稍后重试",
                        detail={
                            "tier": tier,
                            "limit_per_minute": tier_limit,
                            "retry_after_seconds": retry_after,
                        },
                    )
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content=body.model_dump(),
                        headers=rate_headers,
                    )

        response = await call_next(request)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        for hk, hv in rate_headers.items():
            response.headers[hk] = hv

        role_hdr = sanitize_text(request.headers.get("X-Demo-Role") or "default")
        sec_logger.info(
            "access request_id=%s method=%s path=%s role=%s status=%s latency_ms=%s",
            request_id,
            request.method,
            request.url.path,
            role_hdr,
            response.status_code,
            elapsed_ms,
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "Retry-After",
        ],
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict) and "code" in exc.detail and "message" in exc.detail:
            body = ErrorResponse(
                code=str(exc.detail["code"]),
                message=sanitize_text(str(exc.detail["message"])),
                detail=exc.detail.get("detail"),
            )
        else:
            body = ErrorResponse(
                code=f"HTTP_{exc.status_code}",
                message=sanitize_text(str(exc.detail)),
            )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @app.exception_handler(BusinessInvariantError)
    async def business_invariant_handler(
        _request: Request, exc: BusinessInvariantError
    ) -> JSONResponse:
        body = ErrorResponse(
            code=exc.code,
            message=sanitize_text(exc.message),
            detail=exc.detail,
        )
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=body.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            code="VALIDATION_ERROR",
            message="请求参数格式或取值无效",
            detail={"errors": exc.errors()},
        )
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content=body.model_dump())

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        sec_logger.error(
            "unhandled_error path=%s err_type=%s msg=%s",
            request.url.path,
            type(exc).__name__,
            sanitize_text(str(exc)),
        )
        body = ErrorResponse(
            code="INTERNAL_ERROR",
            message="服务端内部错误，请查看后端日志排查堆栈",
        )
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=body.model_dump())

    @app.get("/health", response_model=HealthResponse, tags=["Health"], summary="服务存活检查")
    def get_root_health() -> HealthResponse:
        return build_health_response()

    app.include_router(health_v1_router, prefix="/api/v1")
    app.include_router(issues_v1_router, prefix="/api/v1")
    app.include_router(customers_v1_router, prefix="/api/v1")
    app.include_router(releases_v1_router, prefix="/api/v1")
    app.include_router(investigations_v1_router, prefix="/api/v1")
    app.include_router(evaluations_v1_router, prefix="/api/v1")
    app.include_router(system_v1_router, prefix="/api/v1")
    return app


app = create_app()
