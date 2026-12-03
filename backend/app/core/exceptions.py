"""Ilova xatolari va ularni JSON javobga aylantiruvchi handlerlar.

Javob formati: {"detail": {"code": "...", "message": "...", "errors": [...]}}
`code` — frontend uchun barqaror kalit, `message` — foydalanuvchi tilidagi matn.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.i18n import request_lang, t

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Barcha kutilgan xatolar uchun bazaviy klass."""

    status_code = 400
    default_code = "common.bad_request"

    def __init__(
        self,
        code: str | None = None,
        *,
        headers: dict[str, str] | None = None,
        **params: object,
    ) -> None:
        self.code = code or self.default_code
        self.params = params
        self.headers = headers
        super().__init__(self.code)


class BadRequest(AppError):
    status_code = 400
    default_code = "common.bad_request"


class Unauthorized(AppError):
    status_code = 401
    default_code = "auth.not_authenticated"

    def __init__(self, code: str | None = None, **params: object) -> None:
        super().__init__(code, headers={"WWW-Authenticate": "Bearer"}, **params)


class Forbidden(AppError):
    status_code = 403
    default_code = "auth.forbidden"


class NotFound(AppError):
    status_code = 404
    default_code = "common.not_found"


class Conflict(AppError):
    status_code = 409
    default_code = "common.conflict"


class TooManyRequests(AppError):
    status_code = 429
    default_code = "common.too_many_requests"

    def __init__(self, code: str | None = None, *, retry_after: int = 60, **params: object):
        super().__init__(code, headers={"Retry-After": str(retry_after)}, **params)


def register_exception_handlers(app: FastAPI) -> None:
    """Xato handlerlarini ilovaga ulaydi."""

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        lang = request_lang(request)
        detail: dict[str, object] = {"code": exc.code, "message": t(exc.code, lang, **exc.params)}
        # Oddiy qiymatli parametrlar (masalan, xatoli savol raqami) frontendga ham beriladi
        params = {k: v for k, v in exc.params.items() if isinstance(v, str | int | float | bool)}
        if params:
            detail["params"] = params
        return JSONResponse(
            status_code=exc.status_code, content={"detail": detail}, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        lang = request_lang(request)
        errors = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
            errors.append({"field": ".".join(loc), "message": err.get("msg", "")})
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "code": "common.validation",
                    "message": t("common.validation", lang),
                    "errors": errors,
                }
            },
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Kutilmagan xatolik: %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": {
                    "code": "common.server_error",
                    "message": t("common.server_error", request_lang(request)),
                }
            },
        )
