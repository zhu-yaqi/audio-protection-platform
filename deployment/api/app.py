"""Unified FastAPI gateway for APC and WavMark local course deployment."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import mimetypes
import re
import shutil
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from .artifacts import ArtifactStore, new_id, valid_id
from .auth import (
    Account, AuthConfigError, DUMMY_PASSWORD_HASH, SessionManager, User,
    load_accounts, load_session_secret, verify_password,
)
from .errors import ApiError
from .security import SlidingWindowLimiter
from .settings import ConfigError, Settings
from .worker_runner import run_worker
from .upload_guard import UploadGuard

logger = logging.getLogger("deployment.api")

UPLOAD_ENDPOINTS = {
    "/api/apc/sign": "apc",
    "/api/apc/verify": "apc",
    "/api/wavmark/encode": "wavmark",
    "/api/wavmark/decode": "wavmark",
}


class LoginRequest(BaseModel):
    username: str
    password: str


async def _cleanup_loop(app: FastAPI, interval: float):
    store: ArtifactStore = app.state.artifacts
    while True:
        await asyncio.sleep(max(1.0, float(interval)))
        try:
            removed = store.cleanup_expired()
            if removed["removed_artifacts"] or removed["removed_workdirs"]:
                logger.info("cleanup removed_artifacts=%d removed_workdirs=%d",
                            removed["removed_artifacts"], removed["removed_workdirs"])
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("cleanup_error type=%s", type(exc).__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_file()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            accounts = load_accounts(settings.accounts_file)
            secret = load_session_secret(settings.session_secret_file)
        except AuthConfigError as exc:
            logger.error("startup_config_error %s", str(exc))
            raise
        store = ArtifactStore(
            settings.runtime_dir,
            settings.limits.artifact_ttl_seconds,
            settings.limits.workdir_ttl_seconds,
        )
        store.cleanup_expired()
        app.state.settings = settings
        app.state.accounts = accounts
        app.state.session = SessionManager(secret, settings.session_ttl_seconds)
        app.state.artifacts = store
        app.state.apc_sem = asyncio.Semaphore(settings.limits.apc_concurrency)
        app.state.wavmark_sem = asyncio.Semaphore(settings.limits.wavmark_concurrency)
        app.state.login_limiter = SlidingWindowLimiter(
            settings.limits.login_rate_limit, settings.limits.login_rate_window_seconds
        )
        app.state.api_limiter = SlidingWindowLimiter(
            settings.limits.api_rate_limit, settings.limits.api_rate_window_seconds
        )
        cleanup_task = None
        if settings.limits.cleanup_interval_seconds > 0:
            cleanup_task = asyncio.create_task(
                _cleanup_loop(app, settings.limits.cleanup_interval_seconds)
            )
        logger.info("gateway_started runtime_dir=%s apc_concurrency=%d wavmark_concurrency=%d",
                    settings.runtime_dir, settings.limits.apc_concurrency,
                    settings.limits.wavmark_concurrency)
        try:
            yield
        finally:
            if cleanup_task is not None:
                cleanup_task.cancel()
                try:
                    await cleanup_task
                except asyncio.CancelledError:
                    pass
            logger.info("gateway_stopped")

    app = FastAPI(
        title="Unified Audio Content Protection Platform (APC + WavMark)",
        version="1.0.0",
        description="Local course deployment API gateway. Access is restricted to configured admin and teacher accounts.",
        docs_url="/api/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.enable_docs else None,
        lifespan=lifespan,
    )

    app.add_middleware(UploadGuard, settings=settings, endpoints=UPLOAD_ENDPOINTS)

    # ------------------------------------------------------------------ dependencies
    async def require_user(request: Request) -> User:
        token = request.cookies.get(settings.cookie_name)
        state = request.app.state
        session: SessionManager = state.session
        payload = session.verify(token)
        if not payload:
            raise ApiError(401, "AUTH_REQUIRED", "请先登录")
        accounts: dict[str, Account] = state.accounts
        account = accounts.get(str(payload.get("sub") or ""))
        if account is None:
            raise ApiError(401, "AUTH_REQUIRED", "登录状态无效，请重新登录")
        if str(payload.get("role") or "") != account.role:
            raise ApiError(401, "AUTH_REQUIRED", "登录身份已变更，请重新登录")
        return User(account.username, account.role)

    async def api_access(request: Request, user: User = Depends(require_user)) -> User:
        limiter: SlidingWindowLimiter = request.app.state.api_limiter
        allowed, retry = await limiter.check(user.username)
        if not allowed:
            raise ApiError(429, "RATE_LIMITED", "请求过于频繁，请稍后重试",
                           headers={"Retry-After": str(retry)})
        return user

    def request_id_of(request: Request) -> str:
        rid = getattr(request.state, "request_id", None)
        return rid if valid_id(rid or "") else new_id()

    def client_ip(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    def user_dict(user: User) -> dict:
        return {"username": user.username, "role": user.role, "role_label": user.role_label}

    # ------------------------------------------------------------------ helpers
    async def acquire_slot(sem: asyncio.Semaphore, queue_timeout: float):
        if shutil.disk_usage(settings.runtime_dir).free < 512 * 1024 * 1024:
            raise ApiError(507, "STORAGE_LOW", "服务器可用空间不足，请稍后重试")
        try:
            await asyncio.wait_for(sem.acquire(), timeout=float(queue_timeout))
        except asyncio.TimeoutError:
            raise ApiError(503, "BUSY", "当前处理队列已满，请稍后重试",
                           headers={"Retry-After": "5"}) from None

    async def save_audio_upload(upload: UploadFile, workdir: Path, max_bytes: int) -> tuple[Path, dict]:
        raw_name = Path(str(upload.filename or "").replace("\\", "/")).name
        ext = Path(raw_name).suffix.lower()
        if not ext or ext not in settings.limits.allowed_audio_extensions:
            await upload.close()
            allowed = "、".join(settings.limits.allowed_audio_extensions)
            raise ApiError(415, "UNSUPPORTED_MEDIA", f"不支持的音频文件类型，仅支持：{allowed}")
        dest = workdir / ("input" + ext)
        total = 0
        try:
            with dest.open("wb") as f:
                while True:
                    chunk = await upload.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        raise ApiError(
                            413, "UPLOAD_TOO_LARGE",
                            f"上传文件超过大小上限（{max_bytes / (1024 * 1024):.0f} MiB）",
                        )
                    f.write(chunk)
        finally:
            await upload.close()
        if total == 0:
            raise ApiError(422, "INVALID_AUDIO", "上传的音频文件为空")
        return dest, {"bytes": total, "extension": ext}

    async def save_public_key_upload(upload: UploadFile, workdir: Path) -> Path:
        dest = workdir / "public_key.bin"
        total = 0
        max_bytes = 32 * 1024
        try:
            with dest.open("wb") as f:
                while True:
                    chunk = await upload.read(4096)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        raise ApiError(422, "INVALID_PUBLIC_KEY",
                                       "公钥文件过大或格式无效（支持 32 字节原始公钥、64 位十六进制或 Ed25519 PEM）")
                    f.write(chunk)
        finally:
            await upload.close()
        if total == 0:
            raise ApiError(422, "INVALID_PUBLIC_KEY", "上传的公钥文件为空")
        return dest

    def finalize_response(request: Request, user: User, result: dict, artifact_id: str,
                          workdir: Path, file_map: dict[str, str], operation: str) -> JSONResponse:
        store: ArtifactStore = request.app.state.artifacts
        elapsed_ms = round((time.perf_counter() - request.state.start_time) * 1000.0, 2)
        public = dict(result)
        public["request_id"] = artifact_id
        public["artifact_id"] = artifact_id
        public["elapsed_ms"] = elapsed_ms
        public["operation"] = public.get("operation") or operation
        public = store.finalize(artifact_id, workdir, file_map, public)
        logger.info(
            "operation user=%s role=%s op=%s request_id=%s elapsed_ms=%.1f "
            "status=%s verified=%s decode_status=%s error_type=%s",
            user.username, user.role, public.get("operation"), artifact_id, elapsed_ms,
            public.get("status"), public.get("verified"), public.get("decode_status"),
            public.get("error_type"),
        )
        return JSONResponse(content=public)

    # ------------------------------------------------------------------ middleware
    @app.middleware("http")
    async def request_middleware(request: Request, call_next):
        rid = new_id()
        request.state.request_id = rid
        request.state.start_time = time.perf_counter()
        path = request.url.path
        if path == "/assets/cases" or path.startswith("/assets/cases/") \
                or path == "/assets/samples" or path.startswith("/assets/samples/"):
            return JSONResponse(status_code=404, content={"status": "error", "error_type": "NOT_FOUND"},
                                headers={"Cache-Control": "no-store"})
        try:
            # Reject obviously oversized multipart bodies before FastAPI buffers them.
            if request.method == "POST" and path in UPLOAD_ENDPOINTS:
                service = UPLOAD_ENDPOINTS[path]
                cap = (settings.limits.apc_max_upload_bytes if service == "apc"
                       else settings.limits.wavmark_max_upload_bytes)
                cl = request.headers.get("content-length")
                if cl:
                    try:
                        if int(cl) > cap + 512 * 1024:
                            raise ApiError(
                                413, "UPLOAD_TOO_LARGE",
                                f"上传请求超过大小上限（{cap / (1024 * 1024):.0f} MiB）",
                            )
                    except ValueError:
                        pass
            response = await call_next(request)
        except ApiError as exc:
            content = exc.payload(rid)
            response = JSONResponse(status_code=exc.status_code, content=content)
            for k, v in exc.headers.items():
                response.headers[k] = v
        response.headers["X-Request-ID"] = rid
        response.headers["X-Process-Time-Ms"] = f"{(time.perf_counter() - request.state.start_time) * 1000.0:.1f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            logger.info("request method=%s path=%s status=%s duration_ms=%.1f request_id=%s",
                        request.method, path, response.status_code,
                        (time.perf_counter() - request.state.start_time) * 1000.0, rid)
        return response

    # ------------------------------------------------------------------ exception handlers
    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError):
        rid = getattr(request.state, "request_id", None)
        return JSONResponse(status_code=exc.status_code, content=exc.payload(rid),
                            headers=exc.headers or None)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        rid = getattr(request.state, "request_id", None)
        fields = []
        for err in exc.errors():
            loc = err.get("loc") or ()
            if loc:
                fields.append(str(loc[-1]))
        suffix = f"（{', '.join(sorted(set(fields)))}）" if fields else ""
        err = ApiError(422, "INVALID_REQUEST", "请求参数缺失或格式无效" + suffix)
        return JSONResponse(status_code=422, content=err.payload(rid))

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException):
        rid = getattr(request.state, "request_id", None)
        if exc.status_code == 404:
            err = ApiError(404, "NOT_FOUND", "接口或资源不存在")
        elif exc.status_code == 405:
            err = ApiError(405, "METHOD_NOT_ALLOWED", "请求方法不允许")
        else:
            err = ApiError(exc.status_code, "HTTP_ERROR", "请求处理失败")
        return JSONResponse(status_code=exc.status_code, content=err.payload(rid),
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        rid = getattr(request.state, "request_id", None)
        logger.error("unhandled_error request_id=%s type=%s", rid, type(exc).__name__)
        err = ApiError(500, "INTERNAL_ERROR", "服务器内部错误")
        return JSONResponse(status_code=500, content=err.payload(rid))

    # ------------------------------------------------------------------ static frontend
    @app.get("/assets/favicon.svg", include_in_schema=False)
    async def favicon():
        return FileResponse(settings.frontend_dir / "assets" / "favicon.svg", media_type="image/svg+xml")
    css_dir = settings.frontend_dir / "css"
    if css_dir.is_dir():
        app.mount("/css", StaticFiles(directory=str(css_dir)), name="css")
    js_dir = settings.frontend_dir / "js"
    if js_dir.is_dir():
        app.mount("/js", StaticFiles(directory=str(js_dir)), name="js")

    def index_response():
        index = settings.frontend_dir / "index.html"
        if not index.is_file():
            raise ApiError(404, "NOT_FOUND", "前端页面尚未安装")
        return FileResponse(index, media_type="text/html; charset=utf-8",
                            headers={"Cache-Control": "no-cache"})

    @app.get("/", include_in_schema=False)
    async def index():
        return index_response()

    @app.get("/login", include_in_schema=False)
    async def login_page():
        return index_response()

    # ------------------------------------------------------------------ public/auth
    @app.get("/api/health")
    async def health():
        return {"status": "ok", "service": "unified-audio-content-protection"}

    @app.post("/api/auth/login")
    async def login(payload: LoginRequest, request: Request):
        state = request.app.state
        rid = request_id_of(request)
        allowed, retry = await state.login_limiter.check(client_ip(request))
        if not allowed:
            raise ApiError(429, "RATE_LIMITED", "登录尝试过于频繁，请稍后重试",
                           headers={"Retry-After": str(retry)})
        username = str(payload.username or "").strip()
        password = str(payload.password or "")
        account: Account | None = state.accounts.get(username)
        ok = verify_password(password, account.password_hash if account else DUMMY_PASSWORD_HASH)
        if account is None or not ok:
            logger.warning("login_failed request_id=%s", rid)
            raise ApiError(401, "AUTH_INVALID_CREDENTIALS", "用户名或密码错误")
        user = User(account.username, account.role)
        token = state.session.create(user)
        logger.info("login_ok user=%s role=%s request_id=%s", user.username, user.role, rid)
        resp = JSONResponse({"status": "ok", "user": user_dict(user)})
        resp.set_cookie(
            key=settings.cookie_name, value=token,
            max_age=settings.session_ttl_seconds, httponly=True,
            samesite="lax", secure=settings.cookie_secure, path="/",
        )
        return resp

    @app.post("/api/auth/logout")
    async def logout(request: Request):
        resp = JSONResponse({"status": "ok"})
        resp.delete_cookie(key=settings.cookie_name, path="/")
        return resp

    @app.get("/api/auth/me")
    async def me(user: User = Depends(require_user)):
        return {"status": "ok", "authenticated": True, "user": user_dict(user)}

    # ------------------------------------------------------------------ status/info
    @app.get("/api/status")
    async def status(user: User = Depends(api_access)):
        models = []
        for key, spec in settings.wavmark_models.items():
            models.append({
                "key": key,
                "display_name": spec["display_name"],
                "description": spec["description"],
                "step": spec.get("step"),
                "sha256": spec.get("sha256"),
                "available": bool(settings.wavmark_python.is_file() and Path(spec["checkpoint"]).is_file()),
            })
        apc_public_ready = Path(settings.apc_public_key_file).is_file()
        apc_private_ready = Path(settings.apc_secret_key_file).is_file()
        apc_ready = bool(settings.apc_python.is_file() and apc_public_ready and apc_private_ready)
        return {
            "status": "ok",
            "service": "Unified Audio Content Protection Platform",
            "version": "1.0.0",
            "user": user_dict(user),
            "apc": {
                "available": apc_ready,
                "key_ready": bool(apc_public_ready and apc_private_ready),
                "algorithm": "APC (Asymmetric Phase Coding Audio Watermarking)",
                "core_version": "apcaw 1.0.0",
                "requested_profile": "wb",
                "message_max_bytes": 159,
                "max_duration_seconds": settings.limits.apc_max_duration_seconds,
            },
            "wavmark": {
                "available": any(m["available"] for m in models),
                "models": models,
                "min_duration_seconds": 1.0,
                "max_duration_seconds": settings.limits.wavmark_max_duration_seconds,
                "message_bits": 32,
                "pattern_bits": 10,
                "payload_bits": 22,
                "detection_threshold": settings.wavmark_detection_threshold,
            },
            "cases_available": Path(settings.cases_data_file).is_file(),
            "limits": settings.limits.public_dict(),
        }

    @app.get("/api/apc/info")
    async def apc_info(user: User = Depends(api_access)):
        pk_path = Path(settings.apc_public_key_file)
        info = {
            "available": bool(pk_path.is_file() and settings.apc_secret_key_file.is_file()),
            "requested_profile": "wb",
            "message_max_bytes": 159,
            "max_duration_seconds": settings.limits.apc_max_duration_seconds,
            "public_key_available": pk_path.is_file(),
            "public_key_hex": None,
            "public_key_sha256": None,
        }
        if pk_path.is_file():
            raw = pk_path.read_bytes()
            info["public_key_sha256"] = hashlib.sha256(raw).hexdigest()
            if len(raw) == 32:
                info["public_key_hex"] = raw.hex()
        return {"status": "ok", **info}

    @app.get("/api/apc/public-key")
    async def apc_public_key(user: User = Depends(api_access)):
        pk_path = Path(settings.apc_public_key_file)
        if not pk_path.is_file():
            raise ApiError(503, "SERVICE_KEY_UNAVAILABLE", "服务器演示公钥不可用")
        return FileResponse(
            pk_path, media_type="application/octet-stream",
            filename="apc-demo-public-key.bin",
        )

    @app.get("/api/wavmark/models")
    async def wavmark_models(user: User = Depends(api_access)):
        models = []
        for key, spec in settings.wavmark_models.items():
            models.append({
                "key": key,
                "display_name": spec["display_name"],
                "description": spec["description"],
                "step": spec.get("step"),
                "sha256": spec.get("sha256"),
                "available": bool(settings.wavmark_python.is_file() and Path(spec["checkpoint"]).is_file()),
            })
        return {
            "status": "ok",
            "models": models,
            "default": "official" if "official" in settings.wavmark_models else next(iter(settings.wavmark_models), None),
            "message_bits": 32,
            "pattern_bits": 10,
            "payload_bits": 22,
            "detection_threshold": settings.wavmark_detection_threshold,
        }

    @app.get("/api/cases")
    async def cases(user: User = Depends(api_access)):
        path = Path(settings.cases_data_file)
        if not path.is_file():
            raise ApiError(503, "CASES_UNAVAILABLE", "案例可视化数据尚未生成")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise ApiError(500, "CASES_UNAVAILABLE", "案例数据读取失败") from None
        return data

    def _protected_static(folder: Path, filename: str, pattern: str,
                          not_found_message: str) -> Path:
        if not re.fullmatch(pattern, filename or ""):
            raise ApiError(404, "NOT_FOUND", not_found_message)
        base = folder.resolve()
        target = (base / filename)
        try:
            if not target.is_file() or target.is_symlink():
                raise ApiError(404, "NOT_FOUND", not_found_message)
            if target.resolve(strict=True).parent != base:
                raise ApiError(404, "NOT_FOUND", not_found_message)
            return target
        except ApiError:
            raise
        except OSError:
            raise ApiError(404, "NOT_FOUND", not_found_message) from None

    @app.get("/api/cases-assets/{filename}")
    async def case_asset(filename: str, user: User = Depends(require_user)):
        target = _protected_static(
            settings.frontend_dir / "assets" / "cases", filename,
            r"[A-Za-z0-9_.-]+\.(?:png|jpg|jpeg|svg|webp)",
            "案例图片不存在",
        )
        media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return FileResponse(target, media_type=media_type)

    @app.get("/api/samples/{filename}")
    async def sample_audio(filename: str, user: User = Depends(require_user)):
        target = _protected_static(
            settings.frontend_dir / "assets" / "samples", filename,
            r"[A-Za-z0-9_.-]+\.(?:wav|mp3|flac|ogg)",
            "示例音频不存在",
        )
        return FileResponse(target, media_type="audio/wav")

    # ------------------------------------------------------------------ APC
    @app.post("/api/apc/sign")
    async def apc_sign(
        request: Request,
        audio: UploadFile = File(...),
        message: str = Form(""),
        user: User = Depends(api_access),
    ):
        rid = request_id_of(request)
        store: ArtifactStore = request.app.state.artifacts
        workdir = None
        await acquire_slot(request.app.state.apc_sem, settings.limits.apc_queue_timeout_seconds)
        try:
            if not (Path(settings.apc_secret_key_file).is_file()
                    and Path(settings.apc_public_key_file).is_file()):
                raise ApiError(503, "SERVICE_KEY_UNAVAILABLE", "服务器 APC 演示密钥尚未初始化")
            _, workdir = store.new_workdir(rid)
            input_path, _ = await save_audio_upload(
                audio, workdir, settings.limits.apc_max_upload_bytes
            )
            payload = {
                "operation": "sign",
                "input_path": str(input_path),
                "original_wav_path": str(workdir / "original.wav"),
                "output_path": str(workdir / "watermarked.wav"),
                "secret_key_path": str(Path(settings.apc_secret_key_file).resolve()),
                "message": message,
                "max_duration_seconds": settings.limits.apc_max_duration_seconds,
            }
            result = await run_worker(
                settings, "apc", payload, workdir,
                settings.limits.apc_timeout_seconds, request_id=rid,
            )
            return finalize_response(
                request, user, result, rid, workdir,
                {"original_wav": "original.wav", "watermarked_wav": "watermarked.wav"},
                "sign",
            )
        finally:
            request.app.state.apc_sem.release()
            if workdir is not None:
                store.cleanup_workdir(workdir)

    @app.post("/api/apc/verify")
    async def apc_verify(
        request: Request,
        audio: UploadFile = File(...),
        public_key: UploadFile | None = File(None),
        use_server_key: bool = Form(False),
        user: User = Depends(api_access),
    ):
        rid = request_id_of(request)
        store: ArtifactStore = request.app.state.artifacts
        workdir = None
        await acquire_slot(request.app.state.apc_sem, settings.limits.apc_queue_timeout_seconds)
        try:
            _, workdir = store.new_workdir(rid)
            if public_key is not None and public_key.filename:
                pk_path = await save_public_key_upload(public_key, workdir)
            elif use_server_key:
                server_pk = Path(settings.apc_public_key_file)
                if not server_pk.is_file():
                    raise ApiError(503, "SERVICE_KEY_UNAVAILABLE", "服务器演示公钥不可用")
                pk_path = server_pk
            else:
                raise ApiError(422, "PUBLIC_KEY_REQUIRED", "请上传公钥文件，或选择使用服务器演示公钥")
            input_path, _ = await save_audio_upload(
                audio, workdir, settings.limits.apc_max_upload_bytes
            )
            payload = {
                "operation": "verify",
                "input_path": str(input_path),
                "original_wav_path": str(workdir / "original.wav"),
                "public_key_path": str(Path(pk_path).resolve()),
                "max_duration_seconds": settings.limits.apc_max_duration_seconds,
            }
            result = await run_worker(
                settings, "apc", payload, workdir,
                settings.limits.apc_timeout_seconds, request_id=rid,
            )
            return finalize_response(
                request, user, result, rid, workdir,
                {"original_wav": "original.wav"}, "verify",
            )
        finally:
            request.app.state.apc_sem.release()
            if workdir is not None:
                store.cleanup_workdir(workdir)

    # ------------------------------------------------------------------ WavMark
    def _wavmark_model_payload(model_key: str) -> tuple[str, dict]:
        key = str(model_key or "").strip().lower()
        if key not in settings.wavmark_models:
            raise ApiError(422, "INVALID_MODEL", "不支持的模型，请选择 official 或 wavmark_cv")
        return key, settings.wavmark_models[key]

    @app.post("/api/wavmark/encode")
    async def wavmark_encode(
        request: Request,
        audio: UploadFile = File(...),
        message: str = Form(""),
        model: str = Form("official"),
        user: User = Depends(api_access),
    ):
        rid = request_id_of(request)
        store: ArtifactStore = request.app.state.artifacts
        workdir = None
        await acquire_slot(request.app.state.wavmark_sem, settings.limits.wavmark_queue_timeout_seconds)
        try:
            key, spec = _wavmark_model_payload(model)
            _, workdir = store.new_workdir(rid)
            input_path, _ = await save_audio_upload(
                audio, workdir, settings.limits.wavmark_max_upload_bytes
            )
            payload = {
                "operation": "encode",
                "input_path": str(input_path),
                "original_wav_path": str(workdir / "original.wav"),
                "output_path": str(workdir / "watermarked.wav"),
                "message": message,
                "model": key,
                "model_path": str(Path(spec["checkpoint"]).resolve()),
                "expected_sha256": spec.get("sha256"),
                "max_duration_seconds": settings.limits.wavmark_max_duration_seconds,
                "detection_threshold": settings.wavmark_detection_threshold,
            }
            result = await run_worker(
                settings, "wavmark", payload, workdir,
                settings.limits.wavmark_timeout_seconds, request_id=rid,
            )
            return finalize_response(
                request, user, result, rid, workdir,
                {"original_wav": "original.wav", "watermarked_wav": "watermarked.wav"},
                "encode",
            )
        finally:
            request.app.state.wavmark_sem.release()
            if workdir is not None:
                store.cleanup_workdir(workdir)

    @app.post("/api/wavmark/decode")
    async def wavmark_decode(
        request: Request,
        audio: UploadFile = File(...),
        message: str = Form(""),
        model: str = Form("official"),
        user: User = Depends(api_access),
    ):
        rid = request_id_of(request)
        store: ArtifactStore = request.app.state.artifacts
        workdir = None
        await acquire_slot(request.app.state.wavmark_sem, settings.limits.wavmark_queue_timeout_seconds)
        try:
            key, spec = _wavmark_model_payload(model)
            _, workdir = store.new_workdir(rid)
            input_path, _ = await save_audio_upload(
                audio, workdir, settings.limits.wavmark_max_upload_bytes
            )
            payload = {
                "operation": "decode",
                "input_path": str(input_path),
                "original_wav_path": str(workdir / "original.wav"),
                "message": message,
                "model": key,
                "model_path": str(Path(spec["checkpoint"]).resolve()),
                "expected_sha256": spec.get("sha256"),
                "max_duration_seconds": settings.limits.wavmark_max_duration_seconds,
                "detection_threshold": settings.wavmark_detection_threshold,
            }
            result = await run_worker(
                settings, "wavmark", payload, workdir,
                settings.limits.wavmark_timeout_seconds, request_id=rid,
            )
            return finalize_response(
                request, user, result, rid, workdir,
                {"original_wav": "original.wav"}, "decode",
            )
        finally:
            request.app.state.wavmark_sem.release()
            if workdir is not None:
                store.cleanup_workdir(workdir)

    # ------------------------------------------------------------------ artifacts
    @app.get("/api/artifacts/{artifact_id}/{filename}")
    async def artifact_file(request: Request, artifact_id: str, filename: str,
                            download: int = 0, user: User = Depends(require_user)):
        store: ArtifactStore = request.app.state.artifacts
        path = store.resolve(artifact_id, filename)
        if path is None:
            raise ApiError(404, "NOT_FOUND", "文件不存在或已过期")
        if filename.endswith(".wav"):
            media_type = "audio/wav"
        elif filename.endswith(".json"):
            media_type = "application/json"
        else:
            media_type = "application/octet-stream"
        if download:
            return FileResponse(path, media_type=media_type, filename=filename)
        return FileResponse(path, media_type=media_type)

    return app


app = create_app()
