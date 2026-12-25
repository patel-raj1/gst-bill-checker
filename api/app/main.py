from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.routes import bills, workspaces

app = FastAPI(title="GST bill checker")
MAX_REQUEST = 6 * 1024 * 1024


class TooLarge(Exception):
    pass


class StopLargeRequests:
    """Refuses a large upload before it is held in memory. The size header can be missing or wrong, so the bytes are counted as well.
    uploads.py still checks the exact size of the file."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size = Headers(scope=scope).get("content-length", "0")
        got, over = 0, size.isdigit() and int(size) > MAX_REQUEST

        async def counted() -> Message:
            nonlocal got, over
            message = await receive()
            got += len(message.get("body", b""))
            if got > MAX_REQUEST:
                over = True
                raise TooLarge
            return message

        async def unless_over(message: Message) -> None:
            if not over:  # the framework turns TooLarge into its own "bad request"; ours says why
                await send(message)

        if not over:
            try:
                await self.app(scope, counted, unless_over)
            except TooLarge:
                pass
        if over:
            await JSONResponse({"detail": "This file is larger than 5 MB"}, 413)(scope, receive, send)


app.add_middleware(StopLargeRequests)
app.add_middleware(  # added last, so it also covers the refusal above
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["X-Workspace", "Content-Type"],
)
app.include_router(workspaces.router)
app.include_router(bills.router)
app.include_router(bills.extras)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
