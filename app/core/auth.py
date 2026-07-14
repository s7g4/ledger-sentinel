from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided: str | None = Security(_api_key_header)) -> None:
    # Auth is opt-in: an unset API_KEY (the default) preserves the
    # zero-config demo experience described in the docs. Once an operator
    # sets API_KEY, every route that depends on this starts requiring it.
    if settings.API_KEY and provided != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
