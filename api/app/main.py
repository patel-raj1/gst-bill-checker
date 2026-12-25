from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routes import bills, workspaces

app = FastAPI(title="GST bill checker")
MAX_REQUEST = 6 * 1024 * 1024


@app.middleware("http")
async def stop_large_requests(request: Request, call_next):
    """Refuses a large upload before reading it. uploads.py still checks the exact size."""
    size = request.headers.get("content-length", "0")
    if size.isdigit() and int(size) > MAX_REQUEST:
        return JSONResponse({"detail": "This file is larger than 5 MB"}, 413)
    return await call_next(request)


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
