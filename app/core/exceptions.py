from fastapi import Request
from fastapi.responses import JSONResponse


class AppException(Exception):  # noqa: N818
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail


async def app_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # FastAPI only dispatches to this handler for AppException (see its
    # registration in main.py), so this narrowing always holds at runtime.
    assert isinstance(exc, AppException)
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
