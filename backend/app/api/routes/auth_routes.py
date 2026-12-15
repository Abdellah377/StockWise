from fastapi import APIRouter, HTTPException, Request, Response, status

from app.core.configuration import settings
from app.core.security import create_access_token, login_attempt_limiter, verify_admin_credentials
from app.schemas.auth_schema import AccessTokenResponse, AuthenticationStatusResponse, LoginRequest


router = APIRouter()


@router.get("/status", response_model=AuthenticationStatusResponse)
def authentication_status() -> AuthenticationStatusResponse:
    return AuthenticationStatusResponse(authentication_required=settings.auth_enabled)


@router.post("/login", response_model=AccessTokenResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> AccessTokenResponse:
    if not settings.auth_enabled and not settings.is_production:
        raise HTTPException(status_code=400, detail="Authentication is disabled for this local environment.")

    client_host = request.client.host if request.client else "unknown"
    attempt_key = client_host
    retry_after = login_attempt_limiter.retry_after(attempt_key)
    if retry_after:
        response.headers["Retry-After"] = str(retry_after)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    if not verify_admin_credentials(payload.username, payload.password):
        retry_after = login_attempt_limiter.record_failure(attempt_key)
        headers = {"WWW-Authenticate": "Bearer"}
        if retry_after:
            headers["Retry-After"] = str(retry_after)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers=headers,
        )

    login_attempt_limiter.clear(attempt_key)
    token, expires_in = create_access_token(settings.admin_username)
    response.headers["Cache-Control"] = "no-store"
    return AccessTokenResponse(access_token=token, expires_in=expires_in)
