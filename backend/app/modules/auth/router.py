"""Authentication API routes matching the Part 1 API contract."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    clear_auth_cookie,
    client_ip,
    create_access_token,
    decode_access_token,
    rate_limiter,
    set_auth_cookie,
)
from app.db.models import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserResponse,
)
from app.modules.auth.service import (
    authenticate_user,
    change_user_password,
    delete_user_account,
    register_user,
    revoke_user_tokens,
    update_user_name,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    rate_limiter.check(
        bucket="auth_register",
        key=client_ip(request),
        max_requests=settings.rate_limit_auth_requests,
        window_seconds=settings.rate_limit_auth_window_seconds,
    )
    return register_user(
        db,
        name=payload.name,
        email=payload.email,
        password=payload.password,
    )


@router.post("/login", response_model=UserResponse, status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    rate_limiter.check(
        bucket="auth_login",
        key=client_ip(request),
        max_requests=settings.rate_limit_auth_requests,
        window_seconds=settings.rate_limit_auth_window_seconds,
    )
    user = authenticate_user(db, email=payload.email, password=payload.password)
    token = create_access_token(
        user_id=user.id,
        token_version=user.token_version,
        settings=settings,
    )
    set_auth_cookie(response, token, settings)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    token = request.cookies.get(settings.cookie_name)
    if token:
        payload = decode_access_token(token, settings)
        if payload and isinstance(payload.get("sub"), str):
            user = db.get(User, payload["sub"])
            if user is not None and user.token_version == payload.get("ver"):
                revoke_user_tokens(db, user)
    response.status_code = status.HTTP_204_NO_CONTENT
    clear_auth_cookie(response, settings)
    return response


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.patch("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
def patch_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    return update_user_name(db, current_user, name=payload.name)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def update_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    updated_user = change_user_password(
        db,
        current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    new_token = create_access_token(
        user_id=updated_user.id,
        token_version=updated_user.token_version,
        settings=settings,
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    set_auth_cookie(response, new_token, settings)
    return response


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    payload: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    delete_user_account(
        db,
        current_user,
        password=payload.password,
        settings=settings,
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    clear_auth_cookie(response, settings)
    return response
