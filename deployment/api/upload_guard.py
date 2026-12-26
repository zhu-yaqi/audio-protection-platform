"""Authenticate and bound upload bodies before the multipart parser runs."""
from __future__ import annotations

import asyncio
import tempfile

from starlette.requests import Request
from starlette.responses import JSONResponse


class UploadGuard:
    def __init__(self, app, *, settings, endpoints, max_uploads=4):
        self.app = app
        self.settings = settings
        self.endpoints = endpoints
        self.max_uploads = max_uploads
        self.active = 0

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or scope.get("method") != "POST" or path not in self.endpoints:
            return await self.app(scope, receive, send)
        request = Request(scope)
        state = scope["app"].state
        payload = state.session.verify(request.cookies.get(self.settings.cookie_name))
        account = state.accounts.get(str((payload or {}).get("sub") or ""))
        if not payload or account is None or payload.get("role") != account.role:
            return await self.reject(scope, receive, send, 401, "AUTH_REQUIRED", "请先登录")
        if self.active >= self.max_uploads:
            return await self.reject(scope, receive, send, 503, "BUSY", "上传队列已满，请稍后重试")
        service = self.endpoints[path]
        cap = (self.settings.limits.apc_max_upload_bytes if service == "apc"
               else self.settings.limits.wavmark_max_upload_bytes) + 512 * 1024
        self.active += 1
        try:
            tmp = self.settings.runtime_dir / "tmp"
            tmp.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryFile(dir=tmp) as body:
                total = 0
                try:
                    async with asyncio.timeout(30):
                        while True:
                            event = await receive()
                            if event["type"] == "http.disconnect":
                                return
                            chunk = event.get("body", b"")
                            total += len(chunk)
                            if total > cap:
                                return await self.reject(scope, receive, send, 413, "UPLOAD_TOO_LARGE", "上传请求超过大小上限")
                            body.write(chunk)
                            if not event.get("more_body", False):
                                break
                except TimeoutError:
                    return await self.reject(scope, receive, send, 408, "UPLOAD_TIMEOUT", "上传超时")
                body.seek(0)
                finished = False

                async def replay():
                    nonlocal finished
                    if finished:
                        return await receive()
                    chunk = body.read(64 * 1024)
                    more = body.tell() < total
                    finished = not more
                    return {"type": "http.request", "body": chunk, "more_body": more}

                return await self.app(scope, replay, send)
        finally:
            self.active -= 1

    @staticmethod
    async def reject(scope, receive, send, status, kind, message):
        response = JSONResponse(
            {"status": "error", "error_type": kind, "error_message": message},
            status_code=status,
        )
        await response(scope, receive, send)
